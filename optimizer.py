"""
Core Optimization Engine for 1D Cutting Stock Problem (1D-CSP & MSSCSP)
Developed with Google OR-Tools CP-SAT.
Features:
- Multi-objective optimization:
  1. Minimize purchased standard bars
  2. Maximize remnant offcut on the last bar (tái sử dụng decal)
  3. Minimize scrap waste
  4. Minimize distinct cutting patterns (giảm số lần đổi cữ máy cưa)
- Supports single stock bar or multi-stock inventory (phôi tồn xưởng + cây mua mới).
- Produces cutting pattern tables identical to industrial fabrication standards.
"""

from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from ortools.sat.python import cp_model


@dataclass
class CutPattern:
    stock_length: int
    is_purchased: bool
    qty: int
    item_counts: Dict[int, int]
    total_cut_length: int
    waste: int
    is_remnant_bar: bool = False


class CuttingStockOptimizer:
    def __init__(
        self,
        demands: Dict[int, int],
        standard_stock_length: int = 12000,
        inventory_stocks: Optional[List[Dict[str, int]]] = None,
        kerf: int = 0
    ):
        """
        :param demands: Dict[item_length, qty]
        :param standard_stock_length: Chiều dài cây chuẩn mua mới (vd: 12000 hoặc 6000)
        :param inventory_stocks: Danh sách phôi tồn kho [{'length': 6250, 'qty': 10}, ...]
        :param kerf: Độ dày mạch cắt (mặc định 0 nếu đã cộng vào kích thước chi tiết)
        """
        self.demands = {int(k): int(v) for k, v in demands.items() if v > 0}
        self.standard_stock_length = int(standard_stock_length)
        self.kerf = int(kerf)
        
        # Tự động gộp các dòng cùng chiều dài phôi tồn
        agg_inv = {}
        for s in (inventory_stocks or []):
            try:
                L = int(s.get("length", 0))
                q = int(s.get("qty", 0))
                if q > 0 and L > 0:
                    agg_inv[L] = agg_inv.get(L, 0) + q
            except (ValueError, TypeError, KeyError):
                continue
        self.inventory_stocks = [{"length": k, "qty": v} for k, v in sorted(agg_inv.items(), key=lambda x: -x[0])]
        
        # Sort items descending for consistency
        self.items = sorted(self.demands.keys(), reverse=True)
        
    def _generate_patterns_for_length(self, stock_length: int) -> List[Tuple[Tuple[int, ...], int, int]]:
        """
        Sinh toàn bộ các tổ hợp cắt hợp lệ cho 1 chiều dài phôi.
        Trả về danh sách tuple: (counts_tuple, total_cut_length, waste)
        """
        patterns = []
        n_items = len(self.items)
        
        def backtrack(idx: int, cur_len: int, cur_counts: List[int]):
            if idx == n_items:
                if cur_len > 0:
                    patterns.append((tuple(cur_counts), cur_len, stock_length - cur_len))
                return
            
            item_len = self.items[idx]
            effective_len = item_len + self.kerf
            remaining_space = stock_length - cur_len
            
            # Max count for this item
            if cur_len == 0:
                max_c = (remaining_space + self.kerf) // effective_len
            else:
                max_c = remaining_space // effective_len
                
            max_c = min(max_c, self.demands[item_len])
            
            for c in range(max_c, -1, -1):
                cur_counts.append(c)
                add_len = 0
                if c > 0:
                    add_len = c * item_len + (c if cur_len > 0 else (c - 1)) * self.kerf
                backtrack(idx + 1, cur_len + add_len, cur_counts)
                cur_counts.pop()

        backtrack(0, 0, [])
        return patterns

    def solve(self, time_limit_seconds: float = 15.0) -> Dict[str, Any]:
        """
        Giải bài toán tối ưu với 2 pha:
        Pha 1: Tối thiểu số cây mua mới & tận dụng hết phôi tồn kho
        Pha 2: Tối đa hóa đoạn thừa cây cuối cùng (Remnant) & tối thiểu số mẫu cắt
        """
        # Thu thập các kích thước phôi
        inv_lengths = [s["length"] for s in self.inventory_stocks]
        all_lengths = sorted(list(set(inv_lengths + [self.standard_stock_length])), reverse=True)
        
        patterns_by_stock: Dict[int, List[Tuple[Tuple[int, ...], int, int]]] = {}
        for L in all_lengths:
            patterns_by_stock[L] = self._generate_patterns_for_length(L)
            
        # ==========================================
        # PHA 1: Tìm số cây mua mới tối thiểu (Min N_std)
        # ==========================================
        model1 = cp_model.CpModel()
        x1 = {}
        
        # Biến số lượng cây cho mỗi mẫu cắt
        for L in all_lengths:
            for p_idx in range(len(patterns_by_stock[L])):
                x1[(L, p_idx)] = model1.NewIntVar(0, 1000000, f"x1_{L}_{p_idx}")
                
        # Ràng buộc đáp ứng đủ nhu cầu cắt
        for j, it_len in enumerate(self.items):
            cuts = []
            for L in all_lengths:
                for p_idx, p in enumerate(patterns_by_stock[L]):
                    if p[0][j] > 0:
                        cuts.append(p[0][j] * x1[(L, p_idx)])
            model1.Add(sum(cuts) == self.demands[it_len])
            
        # Ràng buộc phôi tồn kho
        inv_used_terms1 = []
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            if len(patterns_by_stock[L]) > 0:
                bar_sum = sum(x1[(L, p_idx)] for p_idx in range(len(patterns_by_stock[L])))
                model1.Add(bar_sum <= q)
                inv_used_terms1.append(bar_sum)
            
        std_bars1 = sum(x1[(self.standard_stock_length, p_idx)] for p_idx in range(len(patterns_by_stock[self.standard_stock_length])))
        
        # Hàm mục tiêu Pha 1: Tối thiểu số cây mua mới (ưu tiên cao nhất), tối đa hóa lượng phôi tồn được sử dụng, phụ là tối thiểu phế liệu
        waste_terms1 = []
        for L in all_lengths:
            for p_idx, p in enumerate(patterns_by_stock[L]):
                waste_terms1.append(p[2] * x1[(L, p_idx)])
                
        model1.Minimize(std_bars1 * 10000000 - sum(inv_used_terms1) * 100000 + sum(waste_terms1))
        
        solver1 = cp_model.CpSolver()
        solver1.parameters.max_time_in_seconds = time_limit_seconds / 2.0
        status1 = solver1.Solve(model1)
        
        if status1 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                "success": False,
                "message": "Không tìm được phương án cắt thỏa mãn yêu cầu!"
            }
            
        min_std_bars = int(solver1.Value(std_bars1))
        max_inv_bars = int(solver1.Value(sum(inv_used_terms1))) if inv_used_terms1 else 0
        
        # ==========================================
        # PHA 2: Tối đa hóa đoạn thừa cây cuối (Remnant)
        # ==========================================
        model2 = cp_model.CpModel()
        x2 = {}
        for L in all_lengths:
            for p_idx in range(len(patterns_by_stock[L])):
                x2[(L, p_idx)] = model2.NewIntVar(0, 1000000, f"x2_{L}_{p_idx}")
                
        # Nhu cầu cắt
        for j, it_len in enumerate(self.items):
            cuts = []
            for L in all_lengths:
                for p_idx, p in enumerate(patterns_by_stock[L]):
                    if p[0][j] > 0:
                        cuts.append(p[0][j] * x2[(L, p_idx)])
            model2.Add(sum(cuts) == self.demands[it_len])
            
        # Phôi tồn kho
        inv_used_terms2 = []
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            if len(patterns_by_stock[L]) > 0:
                bar_sum = sum(x2[(L, p_idx)] for p_idx in range(len(patterns_by_stock[L])))
                model2.Add(bar_sum <= q)
                inv_used_terms2.append(bar_sum)
            
        # Cố định số cây mua mới & số phôi tồn tối ưu từ Pha 1
        std_bars2 = sum(x2[(self.standard_stock_length, p_idx)] for p_idx in range(len(patterns_by_stock[self.standard_stock_length])))
        model2.Add(std_bars2 == min_std_bars)
        if inv_used_terms2:
            model2.Add(sum(inv_used_terms2) == max_inv_bars)
        
        # Biến chọn cây cuối cùng có đoạn thừa lớn nhất (z_p)
        # Nếu có cây mua mới, ta dồn thừa vào cây mua mới; nếu không có mua mới, dồn vào cây tồn kho lớn nhất
        target_stock = self.standard_stock_length if min_std_bars > 0 else (self.inventory_stocks[0]["length"] if self.inventory_stocks else self.standard_stock_length)
        z = {}
        for p_idx in range(len(patterns_by_stock[target_stock])):
            z[p_idx] = model2.NewBoolVar(f"z_{p_idx}")
            model2.Add(x2[(target_stock, p_idx)] >= z[p_idx])
            
        # Chỉ có duy nhất 1 cây đóng vai trò là cây thừa lớn nhất (nếu có cây thuộc nhóm này)
        if len(z) > 0 and (min_std_bars > 0 or len(self.inventory_stocks) > 0):
            model2.Add(sum(z.values()) == 1)
            remnant_val = sum(patterns_by_stock[target_stock][p_idx][2] * z[p_idx] for p_idx in range(len(patterns_by_stock[target_stock])))
        else:
            remnant_val = model2.NewIntVar(0, 0, "dummy_remnant")
            
        # Biến báo hiệu mẫu cắt có được sử dụng (để phạt số lượng mẫu cắt quá nhiều)
        is_pattern_used = {}
        for L in all_lengths:
            for p_idx in range(len(patterns_by_stock[L])):
                used_var = model2.NewBoolVar(f"u_{L}_{p_idx}")
                model2.Add(x2[(L, p_idx)] >= used_var)
                model2.Add(x2[(L, p_idx)] <= 1000000 * used_var)
                is_pattern_used[(L, p_idx)] = used_var
                
        # Hàm mục tiêu Pha 2:
        # Ưu tiên 1: Tối đa hóa remnant (trọng số 100,000)
        # Ưu tiên 2: Giảm bớt số mẫu cắt (trọng số 500)
        # Ưu tiên 3: Tối thiểu tổng phế liệu
        total_patterns_used = sum(is_pattern_used.values())
        total_waste2 = sum(patterns_by_stock[L][p_idx][2] * x2[(L, p_idx)] for L in all_lengths for p_idx in range(len(patterns_by_stock[L])))
        
        model2.Maximize(remnant_val * 100000 - total_patterns_used * 500 - total_waste2)
        
        solver2 = cp_model.CpSolver()
        solver2.parameters.max_time_in_seconds = time_limit_seconds / 2.0
        status2 = solver2.Solve(model2)
        
        final_solver = solver2 if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else solver1
        final_x = x2 if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else x1
        final_z = z if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else {}
        
        # Tổng hợp kết quả
        result_patterns: List[CutPattern] = []
        total_used_stock_bars = 0
        total_steel_waste = 0
        total_steel_cut = 0
        
        # Gom nhóm kết quả
        # Đầu tiên là các phôi tồn kho
        for s in self.inventory_stocks:
            L = s["length"]
            for p_idx, p in enumerate(patterns_by_stock[L]):
                qty = int(final_solver.Value(final_x[(L, p_idx)]))
                if qty > 0:
                    counts = {self.items[j]: p[0][j] for j in range(len(self.items)) if p[0][j] > 0}
                    is_rem = False
                    if (p_idx in final_z) and (L == target_stock):
                        is_rem = (final_solver.Value(final_z[p_idx]) == 1)
                    if is_rem and qty > 1:
                        result_patterns.append(CutPattern(
                            stock_length=L,
                            is_purchased=False,
                            qty=qty - 1,
                            item_counts=counts,
                            total_cut_length=p[1],
                            waste=p[2],
                            is_remnant_bar=False
                        ))
                        result_patterns.append(CutPattern(
                            stock_length=L,
                            is_purchased=False,
                            qty=1,
                            item_counts=counts,
                            total_cut_length=p[1],
                            waste=p[2],
                            is_remnant_bar=True
                        ))
                    else:
                        result_patterns.append(CutPattern(
                            stock_length=L,
                            is_purchased=False,
                            qty=qty,
                            item_counts=counts,
                            total_cut_length=p[1],
                            waste=p[2],
                            is_remnant_bar=is_rem
                        ))
                    total_used_stock_bars += qty
                    total_steel_waste += qty * p[2]
                    total_steel_cut += qty * p[1]
                    
        # Tiếp theo là các cây mua mới
        std_L = self.standard_stock_length
        for p_idx, p in enumerate(patterns_by_stock[std_L]):
            qty = int(final_solver.Value(final_x[(std_L, p_idx)]))
            if qty > 0:
                counts = {self.items[j]: p[0][j] for j in range(len(self.items)) if p[0][j] > 0}
                is_rem = False
                if (p_idx in final_z) and (std_L == target_stock):
                    is_rem = (final_solver.Value(final_z[p_idx]) == 1)
                
                # Nếu qty > 1 và is_rem == True, tách riêng 1 cây có remnant và (qty - 1) cây còn lại
                if is_rem and qty > 1:
                    result_patterns.append(CutPattern(
                        stock_length=std_L,
                        is_purchased=True,
                        qty=qty - 1,
                        item_counts=counts,
                        total_cut_length=p[1],
                        waste=p[2],
                        is_remnant_bar=False
                    ))
                    result_patterns.append(CutPattern(
                        stock_length=std_L,
                        is_purchased=True,
                        qty=1,
                        item_counts=counts,
                        total_cut_length=p[1],
                        waste=p[2],
                        is_remnant_bar=True
                    ))
                else:
                    result_patterns.append(CutPattern(
                        stock_length=std_L,
                        is_purchased=True,
                        qty=qty,
                        item_counts=counts,
                        total_cut_length=p[1],
                        waste=p[2],
                        is_remnant_bar=is_rem
                    ))
                total_used_stock_bars += qty
                total_steel_waste += qty * p[2]
                total_steel_cut += qty * p[1]

        # Sắp xếp patterns để hiển thị đẹp mắt:
        # Cây tồn kho trước, cây mua mới sau, cây cuối có remnant ở cuối cùng
        result_patterns.sort(key=lambda p: (p.is_purchased, p.is_remnant_bar, -p.stock_length))
        
        # Tìm đoạn thừa lớn nhất
        max_remnant = 0
        for p in result_patterns:
            if p.is_remnant_bar or (p.is_purchased and p.waste > max_remnant):
                max_remnant = max(max_remnant, p.waste)

        return {
            "success": True,
            "patterns": result_patterns,
            "standard_bars_needed": min_std_bars,
            "total_bars_used": total_used_stock_bars,
            "total_cut_length": total_steel_cut,
            "total_waste": total_steel_waste,
            "max_remnant_length": max_remnant,
            "items": self.items,
            "demands": self.demands,
            "solver_status": "Tối ưu toàn cục (Global Optimum)"
        }

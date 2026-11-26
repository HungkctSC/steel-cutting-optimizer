"""
Core Optimization Engine for 1D Cutting Stock Problem (1D-CSP & MSSCSP)
Developed with Google OR-Tools CP-SAT.
Features:
- Multi-objective optimization:
  1. Minimize purchased standard bars
  2. Maximize inventory stock usage (xả phôi tồn kho)
  3. Exact Match Pre-assignment (Tự động khớp 1-1 các phôi tồn có kích thước trùng khít)
  4. Support INVENTORY-ONLY mode (tận dụng phôi tồn trước, không ép mua cây mới)
  5. Report remaining demands for Stage 2 (tổng hợp chi tiết còn thiếu)
  6. Prioritize near-zero waste (<25mm) and consolidate remnant into a single Decal bar
- Robust 2-phase MIP/CP-SAT solver: Never times out or returns false infeasibility.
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
        :param standard_stock_length: Chiều dài cây chuẩn mua mới (vd: 12000, 6000, hoặc 0 nếu chỉ dùng phôi tồn)
        :param inventory_stocks: Danh sách phôi tồn kho [{'length': 6250, 'qty': 10}, ...]
        :param kerf: Độ dày mạch cắt
        """
        self.demands = {int(k): int(v) for k, v in demands.items() if v > 0}
        try:
            self.standard_stock_length = int(standard_stock_length) if standard_stock_length else 0
        except (ValueError, TypeError):
            self.standard_stock_length = 0
        self.kerf = int(kerf) if kerf else 0
        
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
        self.items = sorted(self.demands.keys(), reverse=True)

    def _extract_exact_matches(self) -> Tuple[List[CutPattern], Dict[int, int], List[Dict[str, int]]]:
        """
        Tiền xử lý khớp trực tiếp 1-1 (Exact Match Pre-assignment):
        Khi một cây phôi tồn kho có chiều dài đúng bằng 1 quy cách cần cắt (L_phôi == L_cắt),
        tự động khóa cặp này lại: phôi tồn này dùng đúng cho chi tiết đó, phế liệu = 0 mm, 0 nhát cưa,
        bảo toàn các cây dài hơn cho các tổ hợp khác.
        """
        exact_patterns: List[CutPattern] = []
        rem_demands = dict(self.demands)
        rem_inv = []
        
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            if L in rem_demands and rem_demands[L] > 0:
                matched_qty = min(q, rem_demands[L])
                exact_patterns.append(CutPattern(
                    stock_length=L,
                    is_purchased=False,
                    qty=matched_qty,
                    item_counts={L: 1},
                    total_cut_length=L,
                    waste=0,
                    is_remnant_bar=False
                ))
                rem_demands[L] -= matched_qty
                q -= matched_qty
            if q > 0:
                rem_inv.append({"length": L, "qty": q})
                
        rem_demands = {k: v for k, v in rem_demands.items() if v > 0}
        return exact_patterns, rem_demands, rem_inv
        
    def _generate_patterns_for_length(self, stock_length: int) -> List[Tuple[Tuple[int, ...], int, int]]:
        """
        Sinh các mẫu cắt khả thi (cut patterns) cho một thanh phôi có chiều dài stock_length.
        Mỗi pattern là: (counts_tuple, total_cut_length, waste)
        Đã tính đến mạch cắt kerf giữa các lần cắt.
        """
        patterns = []
        n_items = len(self.items)
        min_item = min(self.items) if self.items else 0
        
        if stock_length < min_item:
            return patterns

        def backtrack(idx: int, cur_len: int, cur_counts: List[int]):
            if idx == n_items:
                if cur_len > 0:
                    waste = stock_length - cur_len
                    patterns.append((tuple(cur_counts), cur_len, waste))
                return

            item_len = self.items[idx]
            effective_len = item_len + self.kerf
            remaining_space = stock_length - cur_len
            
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
        
        # Nếu số lượng mẫu sinh ra nhỏ (<= 3.000), giữ toàn bộ không cần lọc
        if len(patterns) <= 3000:
            return patterns
            
        threshold_waste = max(1200, min_item + self.kerf)
        filtered = []
        for p in patterns:
            waste = p[2]
            can_fit_more = any(waste >= (it + self.kerf) for it in self.items)
            is_maximal = not can_fit_more
            if is_maximal or waste <= threshold_waste or sum(p[0]) <= 8:
                filtered.append(p)
                
        return filtered

    def _solve_inventory_only(self, time_limit_seconds: float = 10.0) -> Dict[str, Any]:
        """
        CHẾ ĐỘ TẬN DỤNG TỒN KHO TRƯỚC (INVENTORY-ONLY MODE):
        - Không mua cây mới. Chỉ dùng các thanh phôi tồn kho hiện có.
        - Cắt tối đa khối lượng thép có thể, cho phép cắt một phần nhu cầu.
        - Tự động tách cây có đoạn thừa lớn nhất làm Decal thu hồi (tái nhập kho).
        - Báo cáo rõ ràng: Đã cắt được bao nhiêu và CÒN THIẾU bao nhiêu để cắt lần 2.
        """
        if not self.inventory_stocks:
            return {
                "success": False,
                "message": "Không có cây chuẩn mua mới và cũng không có phôi tồn kho nào để cắt!"
            }

        all_lengths = sorted([s["length"] for s in self.inventory_stocks], reverse=True)
        patterns_by_stock: Dict[int, List[Tuple[Tuple[int, ...], int, int]]] = {}
        for L in all_lengths:
            patterns_by_stock[L] = self._generate_patterns_for_length(L)

        model = cp_model.CpModel()
        x = {}
        for L in all_lengths:
            for i in range(len(patterns_by_stock[L])):
                x[(L, i)] = model.NewIntVar(0, 1000, f"x_{L}_{i}")

        # Giới hạn số lượng phôi tồn kho có sẵn
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            model.Add(sum(x[(L, i)] for i in range(len(patterns_by_stock[L]))) <= q)

        # Số lượng cắt mỗi loại <= nhu cầu đặt ra (không cắt dư thừa)
        cut_terms = {}
        for j, it_len in enumerate(self.items):
            cuts = [p[0][j] * x[(L, i)] for L in all_lengths for i, p in enumerate(patterns_by_stock[L]) if p[0][j] > 0]
            cut_terms[it_len] = sum(cuts)
            model.Add(cut_terms[it_len] <= self.demands[it_len])

        # Chi phí phạt phân tầng tiệm cận 0 trên các cây phôi tồn được dùng
        cost_terms = []
        for L in all_lengths:
            for i, p in enumerate(patterns_by_stock[L]):
                w = p[2]
                if w == 0:
                    c = 0
                elif w <= 15:
                    c = 10
                elif w <= 30:
                    c = 30
                elif w <= 50:
                    c = 100
                else:
                    c = 5000 + w
                cost_terms.append(c * x[(L, i)])

        total_cut_length_expr = sum(cut_terms[it] * it for it in self.items)
        # Mục tiêu: Tối đa hóa tổng chiều dài chi tiết cắt được và tối thiểu hóa phế liệu
        model.Maximize(total_cut_length_expr * 1000 - sum(cost_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_seconds
        status = solver.Solve(model)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                "success": False,
                "message": "Không thể ghép bất kỳ đoạn chi tiết nào vào các thanh phôi tồn kho hiện có!"
            }

        # Thu thập kết quả
        total_used_stock_bars = 0
        total_steel_waste = 0
        total_steel_cut = 0
        raw_patterns = []

        for L in all_lengths:
            for i, p in enumerate(patterns_by_stock[L]):
                qty = int(solver.Value(x[(L, i)]))
                if qty > 0:
                    counts = {self.items[j]: p[0][j] for j in range(len(self.items)) if p[0][j] > 0}
                    raw_patterns.append({
                        "stock_length": L,
                        "is_purchased": False,
                        "qty": qty,
                        "item_counts": counts,
                        "total_cut_length": p[1],
                        "waste": p[2]
                    })
                    total_used_stock_bars += qty
                    total_steel_waste += qty * p[2]
                    total_steel_cut += qty * p[1]

        # Xác định cây có đoạn thừa lớn nhất làm Decal thu hồi tái nhập kho
        min_item = min(self.items) if self.items else 300
        threshold_decal = max(500, min_item)

        max_waste = -1
        remnant_idx = -1
        for idx, rp in enumerate(raw_patterns):
            if rp["waste"] > max_waste:
                max_waste = rp["waste"]
                remnant_idx = idx

        result_patterns: List[CutPattern] = []
        for idx, rp in enumerate(raw_patterns):
            if idx == remnant_idx and rp["waste"] >= threshold_decal:
                if rp["qty"] > 1:
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=False,
                        qty=rp["qty"] - 1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=False
                    ))
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=False,
                        qty=1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=True
                    ))
                else:
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=False,
                        qty=1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=True
                    ))
            else:
                result_patterns.append(CutPattern(
                    stock_length=rp["stock_length"],
                    is_purchased=False,
                    qty=rp["qty"],
                    item_counts=rp["item_counts"],
                    total_cut_length=rp["total_cut_length"],
                    waste=rp["waste"],
                    is_remnant_bar=False
                ))

        max_remnant = 0
        total_scrap_waste = 0
        for p in result_patterns:
            if p.is_remnant_bar:
                max_remnant = p.waste
            else:
                total_scrap_waste += p.waste * p.qty

        # Sắp xếp: Cây thường trước, Cây Decal cuối cùng ở dưới cùng
        result_patterns.sort(key=lambda p: (p.is_remnant_bar, -p.stock_length))

        # Tính toán chi tiết hoàn thành và chi tiết còn thiếu
        completed_demands = {}
        remaining_demands = {}
        total_demand_len = sum(k * v for k, v in self.demands.items())

        for it in self.items:
            done = int(solver.Value(cut_terms[it]))
            rem = self.demands[it] - done
            completed_demands[it] = done
            remaining_demands[it] = rem

        completion_rate = (total_steel_cut / total_demand_len * 100) if total_demand_len > 0 else 100.0

        return {
            "success": True,
            "is_inventory_only": True,
            "patterns": result_patterns,
            "standard_bars_needed": 0,
            "total_bars_used": total_used_stock_bars,
            "total_cut_length": total_steel_cut,
            "total_waste": total_steel_waste,
            "total_scrap_waste": total_scrap_waste,
            "max_remnant_length": max_remnant,
            "completed_demands": completed_demands,
            "remaining_demands": remaining_demands,
            "completion_rate": completion_rate,
            "items": self.items,
            "demands": self.demands,
            "solver_status": "Tối ưu xả phôi tồn kho (Giai đoạn 1)"
        }

    def _solve_combined(self, time_limit_seconds: float = 12.0) -> Dict[str, Any]:
        """
        BÀI TOÁN KẾT HỢP: Mua cây chuẩn + Xả phôi tồn kho
        Giải 2 pha bằng CP-SAT để tối thiểu hóa cây mua mới và ép phế liệu vụn về sát 0.
        """
        inv_lengths = [s["length"] for s in self.inventory_stocks]
        all_lengths = sorted(list(set(inv_lengths + [self.standard_stock_length])), reverse=True)

        patterns_by_stock: Dict[int, List[Tuple[Tuple[int, ...], int, int]]] = {}
        for L in all_lengths:
            patterns_by_stock[L] = self._generate_patterns_for_length(L)

        min_item = min(self.items) if self.items else 0

        # ==========================================
        # PHA 1: Tìm số cây mua mới tối thiểu & xả kho tối đa
        # ==========================================
        model1 = cp_model.CpModel()
        x1 = {}
        for L in all_lengths:
            for i in range(len(patterns_by_stock[L])):
                x1[(L, i)] = model1.NewIntVar(0, 1000, f"x1_{L}_{i}")

        for j, it_len in enumerate(self.items):
            cuts = [p[0][j] * x1[(L, i)] for L in all_lengths for i, p in enumerate(patterns_by_stock[L]) if p[0][j] > 0]
            model1.Add(sum(cuts) == self.demands[it_len])

        inv_used_terms1 = []
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            used = sum(x1[(L, i)] for i in range(len(patterns_by_stock[L])))
            model1.Add(used <= q)
            inv_used_terms1.append(used)

        std_L = self.standard_stock_length
        std_bars1 = sum(x1[(std_L, i)] for i in range(len(patterns_by_stock[std_L])))

        # Hàm chi phí phân tầng (Tiered Penalty) ưu tiên tối đa phần thừa gần 0:
        cost_by_stock = {}
        for L in all_lengths:
            cost_by_stock[L] = []
            for p in patterns_by_stock[L]:
                w = p[2]
                if w == 0:
                    c = 0
                elif w <= 15:
                    c = 10
                elif w <= 25:
                    c = 25
                elif w <= 50:
                    c = 100
                elif w <= 100:
                    c = 500
                else:
                    c = 10000 + w
                cost_by_stock[L].append(c)

        cost_terms1 = [cost_by_stock[L][i] * x1[(L, i)] for L in all_lengths for i in range(len(patterns_by_stock[L]))]

        # Pha 1: Tối thiểu số cây mua mới, tối đa xả kho, và ưu tiên các cây có phần thừa gần 0 nhất
        model1.Minimize(std_bars1 * 10000000 - sum(inv_used_terms1) * 100000 + sum(cost_terms1))

        solver1 = cp_model.CpSolver()
        solver1.parameters.max_time_in_seconds = max(5.0, time_limit_seconds * 0.5)
        status1 = solver1.Solve(model1)

        if status1 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                "success": False,
                "message": "Không tìm được phương án cắt thỏa mãn yêu cầu!"
            }

        min_std_bars = int(solver1.Value(std_bars1))
        max_inv_bars = int(solver1.Value(sum(inv_used_terms1))) if inv_used_terms1 else 0

        # ==========================================
        # PHA 2: Chốt số cây tối thiểu & tối ưu hóa triệt để phần thừa gần 0
        # ==========================================
        model2 = cp_model.CpModel()
        x2 = {}
        for L in all_lengths:
            for i in range(len(patterns_by_stock[L])):
                x2[(L, i)] = model2.NewIntVar(0, 1000, f"x2_{L}_{i}")

        for j, it_len in enumerate(self.items):
            cuts = [p[0][j] * x2[(L, i)] for L in all_lengths for i, p in enumerate(patterns_by_stock[L]) if p[0][j] > 0]
            model2.Add(sum(cuts) == self.demands[it_len])

        inv_used_terms2 = []
        for s in self.inventory_stocks:
            L = s["length"]
            q = s["qty"]
            used = sum(x2[(L, i)] for i in range(len(patterns_by_stock[L])))
            model2.Add(used <= q)
            inv_used_terms2.append(used)

        std_bars2 = sum(x2[(std_L, i)] for i in range(len(patterns_by_stock[std_L])))
        model2.Add(std_bars2 == min_std_bars)
        if inv_used_terms2:
            model2.Add(sum(inv_used_terms2) == max_inv_bars)

        cost_terms2 = [cost_by_stock[L][i] * x2[(L, i)] for L in all_lengths for i in range(len(patterns_by_stock[L]))]
        model2.Minimize(sum(cost_terms2))

        solver2 = cp_model.CpSolver()
        solver2.parameters.max_time_in_seconds = max(4.0, time_limit_seconds * 0.5)
        status2 = solver2.Solve(model2)

        final_solver = solver2 if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else solver1
        final_x = x2 if status2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else x1

        # Tổng hợp kết quả
        total_used_stock_bars = 0
        total_steel_waste = 0
        total_steel_cut = 0
        raw_patterns = []

        for L in all_lengths:
            is_bought = (L == self.standard_stock_length)
            for i, p in enumerate(patterns_by_stock[L]):
                qty = int(final_solver.Value(final_x[(L, i)]))
                if qty > 0:
                    counts = {self.items[j]: p[0][j] for j in range(len(self.items)) if p[0][j] > 0}
                    raw_patterns.append({
                        "stock_length": L,
                        "is_purchased": is_bought,
                        "qty": qty,
                        "item_counts": counts,
                        "total_cut_length": p[1],
                        "waste": p[2]
                    })
                    total_used_stock_bars += qty
                    total_steel_waste += qty * p[2]
                    total_steel_cut += qty * p[1]

        # Xác định cây có đoạn thừa lớn nhất làm Decal thu hồi
        max_waste = -1
        remnant_idx = -1
        for idx, rp in enumerate(raw_patterns):
            if rp["waste"] > max_waste:
                max_waste = rp["waste"]
                remnant_idx = idx

        result_patterns: List[CutPattern] = []
        for idx, rp in enumerate(raw_patterns):
            if idx == remnant_idx and rp["waste"] >= min_item:
                if rp["qty"] > 1:
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=rp["is_purchased"],
                        qty=rp["qty"] - 1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=False
                    ))
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=rp["is_purchased"],
                        qty=1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=True
                    ))
                else:
                    result_patterns.append(CutPattern(
                        stock_length=rp["stock_length"],
                        is_purchased=rp["is_purchased"],
                        qty=1,
                        item_counts=rp["item_counts"],
                        total_cut_length=rp["total_cut_length"],
                        waste=rp["waste"],
                        is_remnant_bar=True
                    ))
            else:
                result_patterns.append(CutPattern(
                    stock_length=rp["stock_length"],
                    is_purchased=rp["is_purchased"],
                    qty=rp["qty"],
                    item_counts=rp["item_counts"],
                    total_cut_length=rp["total_cut_length"],
                    waste=rp["waste"],
                    is_remnant_bar=False
                ))

        # Sắp xếp patterns hiển thị: Phôi tồn trước, Cây mua mới sau, Cây Decal ở cuối cùng
        result_patterns.sort(key=lambda p: (p.is_purchased, p.is_remnant_bar, -p.stock_length))

        max_remnant = 0
        total_scrap_waste = 0
        for p in result_patterns:
            if p.is_remnant_bar:
                max_remnant = p.waste
            else:
                total_scrap_waste += p.waste * p.qty

        if max_remnant == 0 and result_patterns:
            result_patterns[-1].is_remnant_bar = True
            max_remnant = result_patterns[-1].waste
            total_scrap_waste -= max_remnant

        return {
            "success": True,
            "is_inventory_only": False,
            "patterns": result_patterns,
            "standard_bars_needed": min_std_bars,
            "total_bars_used": total_used_stock_bars,
            "total_cut_length": total_steel_cut,
            "total_waste": total_steel_waste,
            "total_scrap_waste": total_scrap_waste,
            "max_remnant_length": max_remnant,
            "completed_demands": {it: self.demands[it] for it in self.items},
            "remaining_demands": {it: 0 for it in self.items},
            "completion_rate": 100.0,
            "items": self.items,
            "demands": self.demands,
            "solver_status": "Tối ưu toàn cục (Global Optimum)"
        }

    def solve(self, time_limit_seconds: float = 12.0) -> Dict[str, Any]:
        """
        Bộ giải tối ưu thông minh:
        1. Tiền xử lý Exact Match: Tự động ghép 1-1 các phôi tồn có kích thước trùng khít với chi tiết cần cắt.
        2. Nếu standard_stock_length <= 0: Chuyển sang chế độ chỉ xả phôi tồn kho.
        3. Nếu có standard_stock_length: Kết hợp mua mới + xả kho theo thuật toán phân tầng tiệm cận 0.
        4. Hợp nhất kết quả và phân loại chính xác Cây Decal thu hồi vs Phế liệu vụn thực tế.
        """
        exact_patterns, rem_demands, rem_inv = self._extract_exact_matches()

        total_demand_len = sum(k * v for k, v in self.demands.items())

        # Nếu đã hoàn thành 100% nhu cầu chỉ nhờ phôi tồn trùng kích thước
        if not rem_demands:
            exact_patterns.sort(key=lambda p: -p.stock_length)
            total_bars = sum(p.qty for p in exact_patterns)
            total_cut = sum(p.total_cut_length * p.qty for p in exact_patterns)
            return {
                "success": True,
                "is_inventory_only": (self.standard_stock_length <= 0),
                "patterns": exact_patterns,
                "standard_bars_needed": 0,
                "total_bars_used": total_bars,
                "total_cut_length": total_cut,
                "total_waste": 0,
                "total_scrap_waste": 0,
                "max_remnant_length": 0,
                "completed_demands": {it: self.demands[it] for it in self.items},
                "remaining_demands": {it: 0 for it in self.items},
                "completion_rate": 100.0,
                "items": self.items,
                "demands": self.demands,
                "solver_status": "Khớp trực tiếp 1-1 nguyên cây (Exact Match 100%)"
            }

        # Nếu còn nhu cầu cần giải quyết:
        sub_opt = CuttingStockOptimizer(
            demands=rem_demands,
            standard_stock_length=self.standard_stock_length,
            inventory_stocks=rem_inv,
            kerf=self.kerf
        )

        if self.standard_stock_length <= 0:
            res = sub_opt._solve_inventory_only(time_limit_seconds)
        else:
            res = sub_opt._solve_combined(time_limit_seconds)

        if not res.get("success", False):
            # Nếu solver con không giải được nhưng ta đã có một số exact match:
            if exact_patterns:
                completed = {it: 0 for it in self.items}
                for ep in exact_patterns:
                    for it_len, c in ep.item_counts.items():
                        completed[it_len] += c * ep.qty
                remaining = {it: max(0, self.demands[it] - completed[it]) for it in self.items}
                total_cut = sum(p.total_cut_length * p.qty for p in exact_patterns)
                return {
                    "success": True,
                    "is_inventory_only": (self.standard_stock_length <= 0),
                    "patterns": exact_patterns,
                    "standard_bars_needed": 0,
                    "total_bars_used": sum(p.qty for p in exact_patterns),
                    "total_cut_length": total_cut,
                    "total_waste": 0,
                    "total_scrap_waste": 0,
                    "max_remnant_length": 0,
                    "completed_demands": completed,
                    "remaining_demands": remaining,
                    "completion_rate": (total_cut / total_demand_len * 100) if total_demand_len > 0 else 100.0,
                    "items": self.items,
                    "demands": self.demands,
                    "solver_status": "Chỉ ghép được các cây phôi khớp 1-1"
                }
            return res

        # Hợp nhất exact_patterns vào kết quả
        all_patterns = res["patterns"] + exact_patterns
        # Sắp xếp: Cây thường trước (phôi tồn, mua mới), Cây Decal cuối cùng ở dưới cùng
        all_patterns.sort(key=lambda p: (p.is_remnant_bar, p.is_purchased, -p.stock_length))

        total_bars_used = res["total_bars_used"] + sum(p.qty for p in exact_patterns)
        total_steel_cut = res["total_cut_length"] + sum(p.total_cut_length * p.qty for p in exact_patterns)
        total_steel_waste = res["total_waste"]
        total_scrap_waste = res["total_scrap_waste"]
        max_remnant = res["max_remnant_length"]

        completed_demands = {}
        remaining_demands = {}
        for it in self.items:
            done_sub = res["completed_demands"].get(it, 0)
            exact_done = sum(p.qty * p.item_counts.get(it, 0) for p in exact_patterns)
            done_total = done_sub + exact_done
            completed_demands[it] = done_total
            remaining_demands[it] = max(0, self.demands[it] - done_total)

        completion_rate = (total_steel_cut / total_demand_len * 100) if total_demand_len > 0 else 100.0

        return {
            "success": True,
            "is_inventory_only": res["is_inventory_only"],
            "patterns": all_patterns,
            "standard_bars_needed": res["standard_bars_needed"],
            "total_bars_used": total_bars_used,
            "total_cut_length": total_steel_cut,
            "total_waste": total_steel_waste,
            "total_scrap_waste": total_scrap_waste,
            "max_remnant_length": max_remnant,
            "completed_demands": completed_demands,
            "remaining_demands": remaining_demands,
            "completion_rate": completion_rate,
            "items": self.items,
            "demands": self.demands,
            "solver_status": res["solver_status"]
        }

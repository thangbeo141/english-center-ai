import logging
from collections import deque
import networkx as nx

logger = logging.getLogger(__name__)


class NextStepKnowledgeGraph:
    """
    Lightweight Knowledge Graph (Property Graph) xây dựng bằng NetworkX cho Trung tâm Tiếng Anh NextStep.
    Phục vụ Hybrid Search (Vector + GraphRAG) theo chuẩn Slide 40-47 (VinUniversity AICB).
    """

    def __init__(self):
        self.graph = nx.DiGraph()
        self._build_graph()

    def _add_entity(self, node_id: str, node_type: str, aliases: list[str] | None = None):
        self.graph.add_node(
            node_id,
            type=node_type,
            aliases=[a.lower() for a in (aliases or [])],
        )

    def _add_relation(self, src: str, relation: str, dst: str, source_ref: str):
        self.graph.add_edge(src, dst, relation=relation, source_ref=source_ref)

    def _build_graph(self):
        # 1. Các Khóa học chính thức
        self._add_entity("IELTS mục tiêu 7.5+", "Course", ["ielts", "7.5", "luyện thi ielts"])
        self._add_entity("TOEIC mục tiêu 450 - 650+", "Course", ["toeic 450", "toeic 650", "luyện thi toeic"])
        self._add_entity("TOEIC 500+", "Course", ["toeic 500", "toeic"])
        self._add_entity("Tiếng Anh công sở & Doanh nghiệp", "Course", ["công sở", "doanh nghiệp"])
        self._add_entity("Tiếng Anh giao tiếp thực hành", "Course", ["giao tiếp"])
        self._add_entity("Tiếng Anh toàn diện 4 kỹ năng", "Course", ["4 kỹ năng", "toàn diện"])

        # 2. Các Điều khoản Quy chế (từ noi_quy_chinh_sach_nextstep.pdf)
        self._add_entity("Điều 1: Chuyên cần & Nghỉ học", "Policy", ["chuyên cần", "nghỉ học", "vắng", "báo trước", "không phép", "có phép"])
        self._add_entity("Điều 2: Bảo lưu khóa học", "Policy", ["bảo lưu", "tạm dừng", "nghỉ giữa chừng", "6 tháng"])
        self._add_entity("Điều 3: Hoàn trả học phí", "Policy", ["hoàn tiền", "hoàn phí", "rút học phí", "rút hồ sơ", "trả lại tiền"])
        self._add_entity("Điều 4: Cam kết chuẩn đầu ra", "Policy", ["cam kết", "đầu ra", "không đạt", "thi trượt", "thi lại", "học lại"])
        self._add_entity("Điều 5: Học thử & Chuyển lớp", "Policy", ["học thử", "chuyển lớp", "đổi lớp", "đổi ca"])

        # 3. Các Quyền lợi (Benefits)
        self._add_entity("Học lại miễn phí 100%", "Benefit", ["học lại miễn phí", "miễn phí 100%"])
        self._add_entity("Bảo lưu tối đa 06 tháng (01 lần/khóa)", "Benefit", ["bảo lưu 6 tháng", "thời hạn bảo lưu"])
        self._add_entity("Hoàn 100% học phí (trừ 100k phí hành chính)", "Benefit", ["hoàn 100%", "trước khai giảng"])
        self._add_entity("Hoàn 50% học phí", "Benefit", ["hoàn 50%", "7 ngày đầu"])
        self._add_entity("Chuyển bảo lưu hoặc Nhượng quyền học", "Benefit", ["nhượng quyền", "chuyển học phí", "sau 14 ngày"])
        self._add_entity("Học thử 01 buổi miễn phí", "Benefit", ["buổi học thử", "trải nghiệm"])
        self._add_entity("Đổi lớp / Đổi ca tối đa 02 lần", "Benefit", ["đổi ca", "chuyển lớp"])

        # 4. Các Điều kiện ràng buộc (Conditions)
        self._add_entity("Chuyên cần >= 80% (quy định chung)", "Condition", ["80%", "đi học"])
        self._add_entity("Nghỉ quá 03 buổi không phép -> Mất cam kết", "Condition", ["3 buổi", "quá 3 buổi", "không phép"])
        self._add_entity("Nghỉ có phép: Báo trước >= 04 tiếng", "Condition", ["4 tiếng", "có phép"])
        self._add_entity("Chuyên cần >= 90% & BTVN >= 95% & KT >= 6.5", "Condition", ["90%", "95%", "6.5", "bài tập"])
        self._add_entity("Thi chính thức trong vòng 45 ngày", "Condition", ["45 ngày", "kỳ thi"])
        self._add_entity("Báo trước >= 03 ngày làm việc", "Condition", ["3 ngày", "văn bản", "email"])
        self._add_entity("Lý do chính đáng: Miễn phí | Khác: 200.000đ", "Condition", ["lệ phí bảo lưu", "200.000", "bệnh tật"])

        # 5. Thiết lập Triples (Subject -[Relation]-> Object) kèm mã nguồn PDF [Điều X]
        # Điều 4: Cam kết đầu ra
        self._add_relation("IELTS mục tiêu 7.5+", "ÁP_DỤNG", "Điều 4: Cam kết chuẩn đầu ra", "Điều 4.1")
        self._add_relation("TOEIC mục tiêu 450 - 650+", "ÁP_DỤNG", "Điều 4: Cam kết chuẩn đầu ra", "Điều 4.1")
        self._add_relation("Điều 4: Cam kết chuẩn đầu ra", "MANG_LẠI", "Học lại miễn phí 100%", "Điều 4.2")
        self._add_relation("Điều 4: Cam kết chuẩn đầu ra", "YÊU_CẦU", "Chuyên cần >= 90% & BTVN >= 95% & KT >= 6.5", "Điều 4.3")
        self._add_relation("Điều 4: Cam kết chuẩn đầu ra", "YÊU_CẦU", "Thi chính thức trong vòng 45 ngày", "Điều 4.2")

        # Quan hệ Multi-hop giữa Điều 1 và Điều 4 (Nghỉ học ảnh hưởng Cam kết!)
        self._add_relation("Điều 1: Chuyên cần & Nghỉ học", "YÊU_CẦU", "Chuyên cần >= 80% (quy định chung)", "Điều 1.1")
        self._add_relation("Điều 1: Chuyên cần & Nghỉ học", "QUY_ĐỊNH", "Nghỉ có phép: Báo trước >= 04 tiếng", "Điều 1.2")
        self._add_relation("Điều 1: Chuyên cần & Nghỉ học", "QUY_ĐỊNH", "Nghỉ quá 03 buổi không phép -> Mất cam kết", "Điều 1.3")
        self._add_relation("Nghỉ quá 03 buổi không phép -> Mất cam kết", "TỪ_CHỐI_ÁP_DỤNG", "Điều 4: Cam kết chuẩn đầu ra", "Điều 1.3")

        # Điều 2: Bảo lưu
        self._add_relation("Điều 2: Bảo lưu khóa học", "CHO_PHÉP", "Bảo lưu tối đa 06 tháng (01 lần/khóa)", "Điều 2.1-2.2")
        self._add_relation("Điều 2: Bảo lưu khóa học", "YÊU_CẦU", "Báo trước >= 03 ngày làm việc", "Điều 2.3")
        self._add_relation("Điều 2: Bảo lưu khóa học", "ÁP_DỤNG_PHÍ", "Lý do chính đáng: Miễn phí | Khác: 200.000đ", "Điều 2.4")

        # Điều 3: Hoàn trả học phí (liên kết Multi-hop sang Điều 2 Bảo lưu!)
        self._add_relation("Điều 3: Hoàn trả học phí", "TRƯỚC_KHAI_GIẢNG_3_NGÀY", "Hoàn 100% học phí (trừ 100k phí hành chính)", "Điều 3.1")
        self._add_relation("Điều 3: Hoàn trả học phí", "TRONG_7_NGÀY_ĐẦU", "Hoàn 50% học phí", "Điều 3.2")
        self._add_relation("Điều 3: Hoàn trả học phí", "SAU_14_NGÀY_CHUYỂN_SANG", "Chuyển bảo lưu hoặc Nhượng quyền học", "Điều 3.3")
        self._add_relation("Chuyển bảo lưu hoặc Nhượng quyền học", "LIÊN_KẾT_VỚI", "Điều 2: Bảo lưu khóa học", "Điều 3.3")

        # Điều 5: Học thử & Chuyển lớp
        self._add_relation("IELTS mục tiêu 7.5+", "HỖ_TRỢ", "Điều 5: Học thử & Chuyển lớp", "Điều 5")
        self._add_relation("Tiếng Anh giao tiếp thực hành", "HỖ_TRỢ", "Điều 5: Học thử & Chuyển lớp", "Điều 5")
        self._add_relation("Tiếng Anh công sở & Doanh nghiệp", "HỖ_TRỢ", "Điều 5: Học thử & Chuyển lớp", "Điều 5")
        self._add_relation("Tiếng Anh toàn diện 4 kỹ năng", "HỖ_TRỢ", "Điều 5: Học thử & Chuyển lớp", "Điều 5")
        self._add_relation("Điều 5: Học thử & Chuyển lớp", "MANG_LẠI", "Học thử 01 buổi miễn phí", "Điều 5.1")
        self._add_relation("Điều 5: Học thử & Chuyển lớp", "MANG_LẠI", "Đổi lớp / Đổi ca tối đa 02 lần", "Điều 5.2")

    def _find_seed_nodes(self, query: str) -> list[str]:
        """Bước 1 & 2 (Slide 43): Entity-first Seed Matching từ câu hỏi."""
        q_lower = query.lower()
        seeds = []
        for node_id, data in self.graph.nodes(data=True):
            if node_id.lower() in q_lower:
                seeds.append(node_id)
                continue
            for alias in data.get("aliases", []):
                if alias in q_lower:
                    seeds.append(node_id)
                    break
        return list(dict.fromkeys(seeds))

    def query_subgraph(self, query: str, max_hops: int = 2, max_triples: int = 12) -> list[dict]:
        """
        Bước 3 & 4 (Slide 44-45): BFS Traversal trên đồ thị vô hướng hóa (để đi được cả 2 chiều nhân-quả)
        và giữ nguyên hướng cạnh gốc khi Textualization.
        """
        seeds = self._find_seed_nodes(query)
        if not seeds:
            return []

        undirected = self.graph.to_undirected()
        visited_nodes = set(seeds)
        queue = deque([(seed, 0) for seed in seeds])
        collected_edges = []
        seen_edge_keys = set()

        while queue and len(collected_edges) < max_triples:
            current, depth = queue.popleft()
            if depth >= max_hops:
                continue

            for neighbor in undirected.neighbors(current):
                # Giữ đúng chiều mũi tên gốc trong DiGraph
                if self.graph.has_edge(current, neighbor):
                    edge_data = self.graph[current][neighbor]
                    triple_key = (current, edge_data["relation"], neighbor)
                    if triple_key not in seen_edge_keys:
                        seen_edge_keys.add(triple_key)
                        collected_edges.append({
                            "subject": current,
                            "relation": edge_data["relation"],
                            "object": neighbor,
                            "source_ref": edge_data["source_ref"],
                        })
                if self.graph.has_edge(neighbor, current):
                    edge_data = self.graph[neighbor][current]
                    triple_key = (neighbor, edge_data["relation"], current)
                    if triple_key not in seen_edge_keys:
                        seen_edge_keys.add(triple_key)
                        collected_edges.append({
                            "subject": neighbor,
                            "relation": edge_data["relation"],
                            "object": current,
                            "source_ref": edge_data["source_ref"],
                        })

                if neighbor not in visited_nodes:
                    visited_nodes.add(neighbor)
                    queue.append((neighbor, depth + 1))

                if len(collected_edges) >= max_triples:
                    break

        return collected_edges

    def format_graph_context(self, query: str, max_hops: int = 2) -> str:
        """Văn bản hóa đồ thị con (Textualization - Slide 45) thành chuỗi bằng chứng có nguồn."""
        triples = self.query_subgraph(query, max_hops=max_hops)
        if not triples:
            return ""
        lines = []
        for idx, t in enumerate(triples, 1):
            lines.append(
                f"[G{idx}] ({t['subject']}) --[{t['relation']}]--> ({t['object']}) [Nguồn: {t['source_ref']}]"
            )
        return "\n".join(lines)


knowledge_graph = NextStepKnowledgeGraph()

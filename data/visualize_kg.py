import os
import sys
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import networkx as nx

# Cho phép chạy trực tiếp từ thư mục gốc hoặc data/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.knowledge_graph import knowledge_graph


def export_knowledge_graph_image(output_path: str = "data/nextstep_knowledge_graph.png"):
    G = knowledge_graph.graph

    plt.figure(figsize=(18, 12), dpi=200)
    plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    color_map = {
        "Course": "#3182CE",     # Xanh dương
        "Policy": "#E53E3E",     # Đỏ
        "Benefit": "#38A169",    # Xanh lá
        "Condition": "#DD6B20",  # Cam
    }

    node_colors = [color_map.get(G.nodes[n].get("type", "Policy"), "#718096") for n in G.nodes()]
    pos = nx.spring_layout(G, k=1.8, iterations=120, seed=42)

    nx.draw_networkx_nodes(
        G, pos,
        node_color=node_colors,
        node_size=2600,
        alpha=0.92,
        edgecolors="#1A202C",
        linewidths=1.2,
    )

    nx.draw_networkx_edges(
        G, pos,
        edge_color="#4A5568",
        arrows=True,
        arrowsize=18,
        arrowstyle="-|>",
        width=1.4,
        connectionstyle="arc3,rad=0.08",
    )

    labels = {n: n if len(n) <= 24 else n[:22] + "..." for n in G.nodes()}
    nx.draw_networkx_labels(
        G, pos,
        labels=labels,
        font_size=8,
        font_weight="bold",
        font_color="white",
    )

    edge_labels = nx.get_edge_attributes(G, "relation")
    nx.draw_networkx_edge_labels(
        G, pos,
        edge_labels=edge_labels,
        font_size=7,
        font_color="#2D3748",
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75),
    )

    legend_handles = [
        mpatches.Patch(color="#3182CE", label="Course (Khóa học)"),
        mpatches.Patch(color="#E53E3E", label="Policy (Điều khoản Quy chế)"),
        mpatches.Patch(color="#38A169", label="Benefit (Quyền lợi học viên)"),
        mpatches.Patch(color="#DD6B20", label="Condition (Điều kiện ràng buộc)"),
    ]
    plt.legend(handles=legend_handles, loc="upper left", fontsize=10, frameon=True)
    plt.title(
        "NextStep English Center — Knowledge Graph (NetworkX Hybrid GraphRAG)",
        fontsize=15,
        fontweight="bold",
        pad=16,
    )
    plt.axis("off")
    plt.tight_layout()

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    plt.savefig(output_path, bbox_inches="tight", facecolor="white")
    plt.close()
    print(f"Saved Knowledge Graph visualization to {output_path} ({G.number_of_nodes()} nodes, {G.number_of_edges()} edges)")


if __name__ == "__main__":
    export_knowledge_graph_image()

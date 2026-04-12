"""Save the clinic booking LangGraph flow to PNG and Mermaid formats."""

from pathlib import Path
import sys

AGENTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = AGENTS_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.booking_agent import booking_graph  # noqa: E402


def save_graph_files() -> None:
    """Export graph as PNG and Mermaid text."""
    graph = booking_graph.get_graph()

    # PNG
    png_path = AGENTS_DIR / "langgraph_flow.png"
    png_data = graph.draw_mermaid_png()
    png_path.write_bytes(png_data)
    print(f"Saved PNG flow to: {png_path}")

    # Mermaid source (useful for docs / README embedding)
    mermaid_path = AGENTS_DIR / "langgraph_flow.mmd"
    mermaid_path.write_text(graph.draw_mermaid())
    print(f"Saved Mermaid source to: {mermaid_path}")


if __name__ == "__main__":
    save_graph_files()

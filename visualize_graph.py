
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from src.workflow.graph import QueryPilotWorkflow

from langchain_core.runnables.graph import (
    CurveStyle,
    MermaidDrawMethod,
    NodeStyles
)


def main():

    workflow = QueryPilotWorkflow(
        retrieval_only=False
    )

    output_dir = Path("architecture")
    output_dir.mkdir(exist_ok=True)

    graph = workflow.graph.get_graph(xray=True)

    # Save Mermaid source
    mermaid = graph.draw_mermaid()

    mermaid_path = output_dir / "querypilot_graph.mmd"

    mermaid_path.write_text(
        mermaid,
        encoding="utf-8"
    )

    # Generate PNG image
    image = graph.draw_mermaid_png(
        curve_style=CurveStyle.LINEAR,
        node_colors=NodeStyles(
            first="#BBF7D0",
            last="#FECACA",
            default="#DBEAFE"
        ),
        draw_method=MermaidDrawMethod.API,
        background_color="white",
        padding=30,
        max_retries=3,
        retry_delay=2.0
    )

    image_path = output_dir / "querypilot_graph.png"

    image_path.write_bytes(image)

    print("Graph generated successfully!")

    print("PNG:", image_path.resolve())

    print("Mermaid:", mermaid_path.resolve())


if __name__ == "__main__":
    main()

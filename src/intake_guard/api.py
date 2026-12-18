from __future__ import annotations

try:
    from fastapi import FastAPI, HTTPException
except ImportError as error:  # pragma: no cover
    raise ImportError(
        "API extras are not installed. Run pip install -e '.[api]' first."
    ) from error

from .agent import IntakeAgent

agent = IntakeAgent()
app = FastAPI(title="Intake Guard", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "packets": len(agent.dataset.packets),
        "documents": len(agent.dataset.documents),
    }


@app.get("/packets")
def packets() -> dict:
    return {
        "packets": [
            packet.to_dict(include_documents=False) for packet in agent.dataset.packets
        ]
    }


@app.post("/packets/{packet_id}/review")
def review_packet(packet_id: str) -> dict:
    try:
        return agent.review_by_id(packet_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/queues/summary")
def queue_summary() -> dict:
    return {"queues": agent.queue_summary()}

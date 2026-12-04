"""python -m oncall_agent serve | demo"""

import argparse
import json
import tempfile

from .config import Settings
from .runtime import Runtime
from .schemas import Decision, IncidentRequest


def show(title, state):
    print(f"\n== {title} ==")
    print(json.dumps(state, ensure_ascii=False, indent=2))


def demo():
    """Run one incident in the terminal; Enter plays the human approver."""
    with tempfile.TemporaryDirectory(prefix="oncall-demo-") as directory:
        runtime = Runtime(Settings(data_dir=directory))
        try:
            state = runtime.start(IncidentRequest())
            show("調查完成，尚未執行任何寫入", state)
            input("\n按 Enter 核准模擬重啟；Ctrl-C 取消：")
            decision = Decision(
                action_id=state["proposal"]["action_id"],
                approved=True,
                reviewer="demo-human",
            )
            show("核准後", runtime.decide(state["incident_id"], decision))
        finally:
            runtime.close()


def main():
    parser = argparse.ArgumentParser(description="晨光外送教學值班助理")
    parser.add_argument("command", choices=["serve", "demo"])
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.command == "demo":
        demo()
        return
    import uvicorn

    uvicorn.run(
        "oncall_agent.api:create_app",
        factory=True,
        host="127.0.0.1",
        port=args.port,
        workers=1,
    )


if __name__ == "__main__":
    main()

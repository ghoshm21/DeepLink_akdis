import networkx as nx
from src.workflows.detective_board import build_detective_graph

def run_test():
    # 1. Setup a dummy graph with a gap
    g = nx.Graph()
    g.add_edge("Elon Musk", "Tesla")
    g.add_edge("SpaceX", "Mars")
    # Gap: Elon Musk <-> SpaceX (No direct link in this graph yet)
    
    # 2. Compile Graph
    app = build_detective_graph()
    
    # 3. Initial State
    initial_state = {
        "knowledge_graph": g,
        "steps_taken": 0,
        "max_steps": 3,
        "hypotheses": [],
        "messages": []
    }
    
    # 4. Run
    print("--- Starting Detective Board Simulation ---")
    try:
        for output in app.stream(initial_state):
            for key, value in output.items():
                print(f"Finished Step: {key}")
    except Exception as e:
        print(f"Workflow Error: {e}")

if __name__ == "__main__":
    run_test()

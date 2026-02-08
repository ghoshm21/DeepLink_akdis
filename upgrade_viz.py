from src.agents.analyst_agent import AnalystAgent

def upgrade():
    print("🚀 Upgrading visualization for 'Trump_GreenLand'...")
    # Initialize analyst for the project
    analyst = AnalystAgent(project_name="Trump_GreenLand")
    
    # Generate the new HTML map
    # Setting min_component_size=3 to keep it clean, or 1 to see everything.
    analyst.visualize(min_component_size=3)
    
    print("\n✅ Success! Open this file in your browser:")
    print("data/Trump_GreenLand/graph/deep_map.html")

if __name__ == "__main__":
    upgrade()


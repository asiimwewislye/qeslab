import sys
import asyncio
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from agents.researcher import researcher
from agents.binary_researcher import binary_researcher
from configs.settings import settings

async def main():
    print("--- QESLAB IDEA INPUT ---")
    print("1. Forex Strategy Idea")
    print("2. Binary Strategy Idea")
    print("3. Run Autonomous Researcher")
    
    choice = input("\nSelect Option: ")
    
    if choice == "1":
        idea = input("Enter Forex Idea (e.g., 'RSI oversold on M15 with H1 trend'): ")
        print(f"\nProcessing Forex Hypothesis via {settings.RESEARCHER_MODEL}...")
        # Placeholder for agent call integration
        print("Hypothesis generated and sent to Auditor.")
        
    elif choice == "2":
        idea = input("Enter Binary Idea (e.g., 'EMA cross on 5M OTC'): ")
        print(f"\nProcessing Binary Hypothesis...")
        print("Binary Strategy stored in Vault.")
        
    elif choice == "3":
        print("\nStarting Autonomous Research Cycle...")
        # Placeholder for Orchestrator trigger
        print("Cycle started. Check logs for progress.")
    
    else:
        print("Invalid choice.")

if __name__ == "__main__":
    asyncio.run(main())

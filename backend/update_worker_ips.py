import os
import sys

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from core.database import get_connection

print("\n" + "="*50)
print("  E.V.E. SYSTEM - MANUAL IP UPDATE TOOL")
print("="*50)

# Dictionary representing workers and their DB capabilities
workers = {
    "megha (Coding)": "%coding%",
    "Kannan (Analysis)": "%analysis%",
    "Niyati (Documentation)": "%documentation%"
}

try:
    conn = get_connection()
    cur = conn.cursor()

    for friendly_name, capability_like in workers.items():
        new_ip = input(f"\nEnter new IP for {friendly_name} (or press Enter to skip): ").strip()
        
        if new_ip:
            # Update the ai_agents table
            cur.execute(
                "UPDATE ai_agents SET host = %s WHERE capability LIKE %s", 
                (new_ip, capability_like)
            )
            print(f"✅ Updated {friendly_name} to {new_ip} in the database.")
        else:
            print(f"⏭️ Skipped {friendly_name}.")

    conn.commit()

    print("\n--- Current Database Registry ---")
    cur.execute("SELECT agent_name, capability, host FROM ai_agents")
    for row in cur.fetchall():
        print(f"[{row['agent_name']}] -> {row['host']}")

    cur.close()
    conn.close()

    print("\n" + "="*50)
    print("✅ DATABASE UPDATE COMPLETE.")
    print("⚠️  REMINDER: Don't forget to also update the 'extra_hosts'")
    print("    section in your 'docker-compose.yml' file if those")
    print("    laptops use hostnames instead of raw IP addresses!")
    print("="*50 + "\n")

except Exception as e:
    print(f"\n❌ Error updating database: {e}")

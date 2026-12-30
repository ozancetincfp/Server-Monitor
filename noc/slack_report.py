"""Old name, kept so the server's cron keeps working until step R8 switches it to:
python -m scripts.send_slack_report
"""

from scripts.send_slack_report import main

if __name__ == "__main__":
    main()

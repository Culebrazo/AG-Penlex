"""
Generic sample data generator for automated unit testing.
Contains no hardcoded personal or corporate identifiers.
"""
from typing import Dict

def generate_sample_files() -> Dict[str, bytes]:
    """Generates synthetic generic document samples for unit tests."""

    timesheet_csv = (
        "Date,Employee,Hours_Logged,Project,Status\n"
        "2026-02-09,User Audit,0.0,Project Alpha,Sick Leave\n"
        "2026-02-10,User Audit,8.0,Project Alpha,Approved\n"
        "2026-02-11,User Audit,0.0,Project Alpha,Personal Leave\n"
        "2026-02-12,User Audit,7.5,Project Alpha,Approved\n"
    )

    activity_csv = (
        "Date,Timestamp,User,Action,System_Hits,IP_Address\n"
        "2026-02-09,2026-02-09T09:14:02,user.audit@example.com,System Export,86,192.168.1.100\n"
        "2026-02-10,2026-02-10T08:30:15,user.audit@example.com,Session Login,142,192.168.1.100\n"
        "2026-02-11,2026-02-11T11:05:22,user.audit@example.com,Records Access,112,192.168.1.100\n"
    )

    doc_txt = (
        "AGREEMENT & POLICIES\n"
        "Date: 2026-01-15\n\n"
        "1. Terms & Conditions:\n"
        "All terms must be strictly observed under applicable regulations.\n"
    )

    return {
        "sample_timesheet.csv": timesheet_csv.encode('utf-8'),
        "system_activity.csv": activity_csv.encode('utf-8'),
        "agreement.txt": doc_txt.encode('utf-8')
    }

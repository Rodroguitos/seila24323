"""
Todoist integration plugin — add, list, and complete tasks.

Requires: Todoist API token (get from https://todoist.com/app/settings/integrations/api)
"""

import requests
from memory.config_manager import get_plugin_config, save_plugin_config

PLUGIN = {
    "name": "todoist",
    "description": (
        "Add a new task to your Todoist, list today's tasks, mark a task as done, "
        "or show your projects. Say 'add buy milk to Todoist', 'what's on my list', "
        "'done with the report', or 'list my projects'. "
        "Requires Todoist API token in PLUGIN SETTINGS."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'add', 'list', 'today', 'done', 'projects'. "
                               "For 'add' and 'done', provide 'task'. For 'add', optionally 'project'."
            },
            "task": {
                "type": "STRING",
                "description": "Task description or name."
            },
            "project": {
                "type": "STRING",
                "description": "Project name (optional, for 'add' action)."
            },
        },
        "required": ["action"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "todoist",
    "title": "Todoist",
    "fields": [
        {
            "key": "api_token",
            "label": "Todoist API Token",
            "type": "password",
            "placeholder": "Get from https://todoist.com/app/settings/integrations/api",
        },
    ],
}


def _todoist_request(token: str, endpoint: str, method: str = "GET", data=None):
    """Make a request to Todoist API."""
    url = f"https://api.todoist.com/rest/v2{endpoint}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=5)
        elif method == "POST":
            resp = requests.post(url, headers=headers, json=data, timeout=5)
        elif method == "DELETE":
            resp = requests.delete(url, headers=headers, timeout=5)
        resp.raise_for_status()
        return resp.json() if resp.text else {}
    except requests.exceptions.HTTPError as e:
        return {"error": f"Todoist API error: {e.response.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute Todoist command."""
    try:
        config = get_plugin_config("todoist")
        token = config.get("api_token", "").strip()
        
        if not token:
            return "Todoist API token not configured. Set it in PLUGIN SETTINGS."
        
        action = parameters.get("action", "").lower()
        task_name = parameters.get("task", "").strip()
        project_name = parameters.get("project", "").strip()
        
        # Add task
        if action == "add":
            if not task_name:
                return "What task should I add?"
            
            # Find project ID if specified
            project_id = None
            if project_name:
                projects = _todoist_request(token, "/projects")
                if isinstance(projects, list):
                    for p in projects:
                        if project_name.lower() in p.get("name", "").lower():
                            project_id = p.get("id")
                            break
            
            payload = {"content": task_name}
            if project_id:
                payload["project_id"] = project_id
            
            result = _todoist_request(token, "/tasks", "POST", payload)
            if "error" in result:
                return result["error"]
            elif "id" in result:
                return f"Added '{task_name}' to Todoist."
            else:
                return "Task added, but got unexpected response."
        
        # List all tasks
        elif action == "list":
            tasks = _todoist_request(token, "/tasks")
            if "error" in tasks:
                return tasks["error"]
            if isinstance(tasks, list):
                if not tasks:
                    return "Your task list is empty."
                task_lines = [f"  • {t.get('content')}" for t in tasks[:10]]
                count = len(tasks)
                suffix = f" (showing first 10 of {count})" if count > 10 else ""
                return "Your tasks:\n" + "\n".join(task_lines) + suffix
            return "Could not fetch tasks."
        
        # Today's tasks
        elif action == "today":
            tasks = _todoist_request(token, "/tasks?filter=today")
            if "error" in tasks:
                return tasks["error"]
            if isinstance(tasks, list):
                if not tasks:
                    return "No tasks for today."
                task_lines = [f"  • {t.get('content')}" for t in tasks]
                return f"Today's tasks ({len(tasks)}):\n" + "\n".join(task_lines)
            return "Could not fetch today's tasks."
        
        # Mark as done
        elif action == "done":
            if not task_name:
                return "Which task should I mark as done?"
            
            # Find task by name
            tasks = _todoist_request(token, "/tasks")
            if isinstance(tasks, list):
                for t in tasks:
                    if task_name.lower() in t.get("content", "").lower():
                        result = _todoist_request(token, f"/tasks/{t.get('id')}/close", "POST")
                        if "error" not in result:
                            return f"Marked '{t.get('content')}' as done."
                        else:
                            return result["error"]
            
            return f"Task '{task_name}' not found."
        
        # List projects
        elif action == "projects":
            projects = _todoist_request(token, "/projects")
            if "error" in projects:
                return projects["error"]
            if isinstance(projects, list):
                if not projects:
                    return "No projects found."
                proj_lines = [f"  • {p.get('name')}" for p in projects]
                return "Your projects:\n" + "\n".join(proj_lines)
            return "Could not fetch projects."
        
        else:
            return f"Unknown action: {action}. Try 'add', 'list', 'today', 'done', or 'projects'."
    
    except Exception as e:
        return f"Todoist error: {e}"

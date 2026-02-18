from fastapi import APIRouter, HTTPException, Request, Form
from typing import List
from app.models import GroupModel
from app.storage import get_all_devices, load_groups, save_groups
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.post("/ui/groups/{name}/edit", response_class=HTMLResponse)
def ui_edit_group(
    request: Request, 
    name: str, 
    latest_build_id: str = Form(...),
    update_url: str = Form(...),
    payload_offset: int = Form(...),
    payload_size: int = Form(...),
    payload_headers: str = Form(...) # Received as a long string from textarea
):
    # Convert newline-separated string back into a list of strings
    headers_list = [h.strip() for h in payload_headers.split("\n") if h.strip()]
    
    groups = load_groups()
    for g in groups:
        if g['name'] == name:
            g['config'].update({
                "latest_build_id": latest_build_id,
                "update_url": update_url,
                "payload_offset": payload_offset,
                "payload_size": payload_size,
                "payload_headers": headers_list # Save as list
            })
    save_groups(groups)
    return ui_groups(request)

@router.get("/ui/groups/{name}/edit-form", response_class=HTMLResponse)
def ui_get_edit_form(request: Request, name: str):
    groups = load_groups()
    group = next((g for g in groups if g['name'] == name), None)
    config = group['config']
    
    # Join the list with newlines so it's easy to edit in a box
    current_headers = "\n".join(config.get('payload_headers', []))
    
    html = f"""
    <tr id="row-{name}">
        <td colspan="5">
            <form hx-post="/admin/ui/groups/{name}/edit" hx-target="#view" class="edit-group-form">
                <div class="grid">
                    <label>Build ID
                        <input type="text" name="latest_build_id" value="{config['latest_build_id']}">
                    </label>
                    <label>Update URL
                        <input type="text" name="update_url" value="{config['update_url']}">
                    </label>
                </div>
                <div class="grid">
                    <label>Offset
                        <input type="number" name="payload_offset" value="{config['payload_offset']}">
                    </label>
                    <label>Size
                        <input type="number" name="payload_size" value="{config['payload_size']}">
                    </label>
                </div>
                <label>Payload Headers (One per line)
                    <textarea name="payload_headers" rows="4">{current_headers}</textarea>
                </label>
                <div style="display: flex; gap: 10px; justify-content: flex-end;">
                    <button type="button" class="secondary" hx-get="/admin/ui/groups" hx-target="#view">Cancel</button>
                    <button type="submit">Save Changes</button>
                </div>
            </form>
        </td>
    </tr>
    """
    return HTMLResponse(content=html)

@router.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@router.get("/ui/devices", response_class=HTMLResponse)
def ui_devices(request: Request):
    devices = get_all_devices()  # This is now sorted alphabetically
    
    if not devices:
        return HTMLResponse(content="<p>No devices have checked in yet.</p>")

    html = "<h3>Device Fleet</h3><table role='grid'><thead><tr>"
    html += "<th>Serial Number</th><th>Build ID</th><th>Last Seen</th></tr></thead><tbody>"
    
    for sn, data in devices.items():
        html += f"<tr>"
        html += f"<td><strong>{sn}</strong></td>"
        html += f"<td><code>{data['build_id']}</code></td>"
        html += f"<td>{data['last_seen']}</td>"
        html += "</tr>"
    
    html += "</tbody></table>"
    return HTMLResponse(content=html)

@router.get("/ui/groups", response_class=HTMLResponse)
def ui_groups(request: Request):
    groups = load_groups()
    html = "<h3>Update Groups</h3><table role='grid'><thead><tr>"
    html += "<th>Group</th><th>Build</th><th>Status</th><th>Allowlist</th><th>Actions</th></tr></thead><tbody>"
    
    # Inside your existing ui_groups loop in admin.py
    for g in groups:
        name = g['name']
        config = g.get('config', {})
        
        html += f"<tr>"
        html += f"<td><strong>{name}</strong></td>"
        html += f"<td><code>{config.get('latest_build_id')}</code></td>"
        html += f"<td><button hx-post='/admin/ui/groups/{name}/toggle' hx-target='#view'>{'ON' if config.get('enabled') else 'OFF'}</button></td>"
        html += f"<td><small>{', '.join(g.get('allowlist', []))}</small></td>"
        html += f"<td>"
        # New Edit Button
        html += f"<button class='outline' hx-get='/admin/ui/groups/{name}/edit-form' hx-target='#view'>Edit Config</button>"
        html += f"</td>"
        html += "</tr>"
        
    html += "</tbody></table>"
    return HTMLResponse(content=html)

@router.post("/ui/groups/{name}/toggle", response_class=HTMLResponse)
def ui_toggle_group(request: Request, name: str):
    groups = load_groups()
    for g in groups:
        if g['name'] == name:
            g['config']['enabled'] = not g['config']['enabled']
    save_groups(groups)
    return ui_groups(request) # Refresh the table

@router.post("/ui/groups/{name}/add-device", response_class=HTMLResponse)
def ui_add_device(request: Request, name: str, serial: str = Form(...)):
    groups = load_groups()
    for g in groups:
        if g['name'] == name and serial not in g['allowlist']:
            g['allowlist'].append(serial)
    save_groups(groups)
    return ui_groups(request) # Refresh the table

@router.get("/groups", response_model=List[GroupModel])
def list_groups():
    """List all configured update groups and their allowlists."""
    return load_groups()

@router.post("/groups")
def create_or_update_group(group: GroupModel):
    """Create a new group or update an existing one (by name)."""
    groups = load_groups()
    
    # Remove existing group if name matches to perform an 'upsert'
    updated_groups = [g for g in groups if g['name'] != group.name]
    updated_groups.append(group.dict())
    
    save_groups(updated_groups)
    return {"status": "success", "message": f"Group '{group.name}' updated."}

@router.delete("/groups/{name}")
def delete_group(name: str):
    """Delete an update group."""
    groups = load_groups()
    new_groups = [g for g in groups if g['name'] != name]
    
    if len(new_groups) == len(groups):
        raise HTTPException(status_code=404, detail="Group not found")
        
    save_groups(new_groups)
    return {"status": "success", "message": f"Group '{name}' deleted."}

# --- Device Management ---

@router.get("/devices")
def read_devices():
    """View all devices that have polled the server."""
    return get_all_devices()
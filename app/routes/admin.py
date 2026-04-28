from fastapi import APIRouter, HTTPException, Request, Form
from typing import List
from app.models import GroupModel
from app.storage import get_all_devices, load_groups, save_groups, get_group_adoption_stats, find_group_for_device_from_groups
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
    payload_headers: str = Form(...),
    priority: int = Form(default=0)
):
    headers_list = [h.strip() for h in payload_headers.split("\n") if h.strip()]

    groups = load_groups()
    for g in groups:
        if g['name'] == name:
            g['config'].update({
                "latest_build_id": latest_build_id,
                "update_url": update_url,
                "payload_offset": payload_offset,
                "payload_size": payload_size,
                "payload_headers": headers_list,
            })
            g['priority'] = priority
    save_groups(groups)
    return ui_groups(request)

@router.get("/ui/groups/{name}/edit-form", response_class=HTMLResponse)
def ui_get_edit_form(request: Request, name: str):
    groups = load_groups()
    group = next((g for g in groups if g['name'] == name), None)
    config = group['config']
    
    current_headers = "\n".join(config.get('payload_headers', []))
    
    current_priority = group.get('priority', 0)
    html = f"""
    <form hx-post="/admin/ui/groups/{name}/edit" hx-target="#view">
        <h3>Edit Group: {name}</h3>

        <div class="form-grid">
            <div class="form-group">
                <label for="build-id">Build ID <span style="color:#555;">*</span></label>
                <input type="text" id="build-id" name="latest_build_id" value="{config['latest_build_id']}" required>
            </div>
            <div class="form-group">
                <label for="update-url">Update URL <span style="color:#555;">*</span></label>
                <input type="text" id="update-url" name="update_url" value="{config['update_url']}" required>
            </div>
        </div>

        <div class="form-grid">
            <div class="form-group">
                <label for="payload-offset">Payload Offset</label>
                <input type="number" id="payload-offset" name="payload_offset" value="{config['payload_offset']}">
            </div>
            <div class="form-group">
                <label for="payload-size">Payload Size <span style="color:#555;">*</span></label>
                <input type="number" id="payload-size" name="payload_size" value="{config['payload_size']}" required>
            </div>
        </div>

        <div class="form-group">
            <label for="payload-headers">Payload Headers <span style="font-size:0.85rem;color:#555;">(One per line)</span></label>
            <textarea id="payload-headers" name="payload_headers" rows="5">{current_headers}</textarea>
        </div>

        <div class="form-grid">
            <div class="form-group">
                <label for="priority-edit">Priority</label>
                <input type="number" id="priority-edit" name="priority" value="{current_priority}" min="0">
                <small style="color:#555;">Higher = matched first when serial is in multiple groups.</small>
            </div>
        </div>

        <div class="action-buttons">
            <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn-primary">Save Changes</button>
        </div>
    </form>
    """
    return HTMLResponse(content=html)

@router.get("/ui/groups/{name}/devices-form", response_class=HTMLResponse)
def ui_devices_form(request: Request, name: str):
    groups = load_groups()
    group = next((g for g in groups if g['name'] == name), None)
    allowlist = group.get('allowlist', [])
    is_all_devices = group.get('all_devices', False)

    devices_html = "".join([f"""
        <div class="device-item">
            <span><strong>{device}</strong></span>
            <button type="button" class="btn-outline btn-small" hx-post="/admin/ui/groups/{name}/remove-device"
                    hx-vals='{{"serial": "{device}"}}' hx-target="#view">Remove</button>
        </div>
    """ for device in allowlist])

    all_devices_banner = ""
    if is_all_devices:
        all_devices_banner = f"""
        <div style="background: #e8e8e8; border: 1px solid #aaa; padding: 1rem; margin-bottom: 1.5rem; display: flex; align-items: center; justify-content: space-between;">
            <div>
                <strong>Global Update Active</strong>
                <div style="font-size: 0.85rem; color: #555; margin-top: 0.25rem;">All devices not in a specific group will receive this update.</div>
            </div>
            <button class="btn-outline btn-small" hx-post="/admin/ui/groups/{name}/toggle-all-devices" hx-target="#view">Disable Global</button>
        </div>
        """
    else:
        all_devices_banner = f"""
        <div style="border: 1px solid #aaa; padding: 1rem; margin-bottom: 1.5rem; display: flex; align-items: center; justify-content: space-between;">
            <div style="font-size: 0.9rem; color: var(--text-secondary);">Enable to push this update to <strong>all devices</strong> not in a specific group.</div>
            <button class="btn-outline btn-small" hx-post="/admin/ui/groups/{name}/toggle-all-devices" hx-target="#view">Enable Global</button>
        </div>
        """

    html = f"""
    <div>
        <h3>Manage Devices: {name}</h3>

        {all_devices_banner}

        <h4>Allowlist ({len(allowlist)} devices)</h4>
        <div style="border: 1px solid #aaa; max-height: 300px; overflow-y: auto;">
            {devices_html if allowlist else '<div style="padding: 1.5rem; color: var(--text-secondary); text-align: center;"><em>No devices in this group yet.</em></div>'}
        </div>

        <h4 style="margin-top: 2rem;">Add Device to Group</h4>
        <form hx-post="/admin/ui/groups/{name}/add-device" hx-target="#view">
            <div class="form-group">
                <label for="serial-{name}">Device Serial Number</label>
                <div style="display: flex; gap: 0.5rem;">
                    <input type="text" id="serial-{name}" name="serial" placeholder="e.g., AIO-001" required style="flex: 1;">
                    <button type="submit" class="btn-primary">Add Device</button>
                </div>
            </div>
        </form>

        <div class="action-buttons" style="margin-top: 2rem;">
            <button type="button" class="btn-secondary" onclick="closeModal()">Done</button>
        </div>
    </div>
    """
    return HTMLResponse(content=html)


@router.post("/ui/groups/{name}/toggle-all-devices", response_class=HTMLResponse)
def ui_toggle_all_devices(request: Request, name: str):
    groups = load_groups()
    for g in groups:
        if g['name'] == name:
            g['all_devices'] = not g.get('all_devices', False)
            break
    save_groups(groups)
    return ui_groups(request)

@router.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(request: Request):
    return templates.TemplateResponse(request, "index.html")

@router.get("/ui/overview", response_class=HTMLResponse)
def ui_overview(request: Request):
    devices = get_all_devices()
    groups = load_groups()

    from datetime import datetime as _dt
    def _is_active(d):
        try:
            return (_dt.utcnow() - _dt.fromisoformat(d.get('last_seen', '').replace('Z', '+00:00')).replace(tzinfo=None)).total_seconds() < 600
        except Exception:
            return False

    total_devices = len(devices)
    active_devices = sum(1 for d in devices.values() if _is_active(d))
    enabled_groups = sum(1 for g in groups if g.get('config', {}).get('enabled', False))
    total_groups = len(groups)

    # Fleet-wide adoption: devices currently on the latest build of their group
    fleet_adopted = 0
    fleet_in_scope = 0
    for g in groups:
        if not g.get('config', {}).get('enabled', False):
            continue
        stats = get_group_adoption_stats(g, devices)
        fleet_adopted += stats["adopted"]
        fleet_in_scope += stats["total"]

    adoption_pct = round(fleet_adopted / fleet_in_scope * 100) if fleet_in_scope else 0

    html = f"""
    <div class="overview-container">
        <h2>Dashboard Overview</h2>

        <div class="stats-grid">
            <div class="stat-card stat-devices">
                <div class="stat-number">{total_devices}</div>
                <div class="stat-label">Total Devices ({active_devices} active)</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">{total_groups}</div>
                <div class="stat-label">Total Groups</div>
            </div>
            <div class="stat-card stat-groups">
                <div class="stat-number">{enabled_groups}</div>
                <div class="stat-label">Active Groups</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">{fleet_adopted}/{fleet_in_scope}</div>
                <div class="stat-label">Fleet Updated ({adoption_pct}%)</div>
            </div>
        </div>

        <section>
            <h3>Quick Actions</h3>
            <div class="quick-actions">
                <button class="btn-primary" hx-get="/admin/ui/groups/create-form" hx-target="#modal-content" onclick="openModal()">+ Create Group</button>
                <button class="btn-primary" hx-get="/admin/ui/devices" hx-target="#view">Devices</button>
                <button class="btn-primary" hx-get="/admin/ui/groups" hx-target="#view">Groups</button>
            </div>
        </section>

        <section>
            <h3>System Status</h3>
            <div class="info-box success">
                <strong>System Healthy</strong><br>
                {total_devices} devices connected, {total_groups} groups configured, {adoption_pct}% of fleet on latest build.
            </div>
        </section>
    </div>
    """
    return HTMLResponse(content=html)

@router.get("/ui/devices", response_class=HTMLResponse)
def ui_devices(request: Request):
    from datetime import datetime as dt
    devices = get_all_devices()
    groups = load_groups()

    if not devices:
        return HTMLResponse(content="""
        <div>
            <h2>Device Fleet</h2>
            <div class="info-box">
                <p><em>No devices have checked in yet. Devices will appear here as they poll the server.</em></p>
            </div>
        </div>
        """)

    total_devices = len(devices)

    html = f"""
    <div>
        <h2>Device Fleet ({total_devices} devices)</h2>

        <div class="table-container">
            <table role="grid">
                <thead>
                    <tr>
                        <th>Serial Number</th>
                        <th>Build</th>
                        <th>Group</th>
                        <th>Update Status</th>
                        <th>Last Check-in</th>
                    </tr>
                </thead>
                <tbody>
    """

    now = dt.utcnow()
    for sn, data in devices.items():
        try:
            last_seen_dt = dt.fromisoformat(data['last_seen'].replace('Z', '+00:00')).replace(tzinfo=None)
            formatted_time = last_seen_dt.strftime('%Y-%m-%d %H:%M')
            is_active = (now - last_seen_dt).total_seconds() < 600
        except Exception:
            formatted_time = data.get('last_seen', '—')
            is_active = False

        active_badge = '<span class="status-badge status-enabled" style="margin-right:0.4rem;">ACTIVE</span>' if is_active else ''

        group = find_group_for_device_from_groups(sn, groups)
        group_cell = f'<code>{group["name"]}</code>' if group else '<span style="color:#aaa;">unassigned</span>'

        update_phase = data.get("update_phase")
        update_progress = data.get("update_progress") or 0
        status_age = None
        if data.get("update_status_at"):
            try:
                status_age = (now - dt.fromisoformat(data["update_status_at"])).total_seconds()
            except Exception:
                pass

        active_phase = update_phase in ("downloading", "installing") and status_age is not None and status_age < 300

        if active_phase:
            label = "DOWNLOADING" if update_phase == "downloading" else "INSTALLING"
            status_html = (
                f'<span class="status-badge">{label}</span>'
                f'<div style="display:flex;align-items:center;gap:0.4rem;margin-top:0.3rem;">'
                f'<div style="background:#ddd;border-radius:3px;width:70px;height:6px;overflow:hidden;">'
                f'<div style="background:#007aff;height:6px;width:{update_progress}%;"></div></div>'
                f'<small>{update_progress}%</small></div>'
            )
        elif update_phase == "failed" and status_age is not None and status_age < 3600:
            status_html = '<span class="status-badge status-disabled">UPDATE FAILED</span>'
        elif group is None:
            status_html = '<span class="status-badge status-disabled">UNASSIGNED</span>'
        else:
            latest = group.get("config", {}).get("latest_build_id")
            if data.get("build_id") == latest:
                status_html = '<span class="status-badge status-enabled">UP TO DATE</span>'
            elif data.get("update_offered_build") == latest:
                status_html = '<span class="status-badge">OFFERED</span>'
            else:
                status_html = '<span class="status-badge status-disabled">PENDING</span>'

        html += f"""
                    <tr>
                        <td>{active_badge}<strong>{sn}</strong></td>
                        <td><code>{data.get('build_id', '—')}</code></td>
                        <td>{group_cell}</td>
                        <td>{status_html}</td>
                        <td><small>{formatted_time}</small></td>
                    </tr>
        """

    html += """
                </tbody>
            </table>
        </div>
    </div>
    """
    return HTMLResponse(content=html)

@router.get("/ui/groups", response_class=HTMLResponse)
def ui_groups(request: Request):
    groups = sorted(load_groups(), key=lambda g: g.get("priority", 0), reverse=True)
    devices = get_all_devices()
    html = "<h2>Update Groups</h2>"

    if not groups:
        html += """
        <div class="info-box">
            <p><em>No groups configured yet. Create your first group to get started.</em></p>
        </div>
        <button class="btn-primary" hx-get='/admin/ui/groups/create-form' hx-target='#modal-content' onclick='openModal()'>+ Create First Group</button>
        """
        return HTMLResponse(content=html)

    html += """
    <div class="table-container">
        <table role="grid">
            <thead>
                <tr>
                    <th>Priority</th>
                    <th>Group Name</th>
                    <th>Build ID</th>
                    <th>Status</th>
                    <th>Devices</th>
                    <th>Adoption</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
    """

    for g in groups:
        name = g['name']
        config = g.get('config', {})
        allowlist = g.get('allowlist', [])
        is_enabled = config.get('enabled', False)
        is_all_devices = g.get('all_devices', False)
        priority = g.get('priority', 0)

        status_badge = '<span class="status-badge status-enabled">ENABLED</span>' if is_enabled else '<span class="status-badge status-disabled">DISABLED</span>'
        devices_cell = '<span class="status-badge status-active">ALL DEVICES</span>' if is_all_devices else f'<strong>{len(allowlist)}</strong>'

        stats = get_group_adoption_stats(g, devices)
        if stats["total"] > 0:
            pct = round(stats["adopted"] / stats["total"] * 100)
            adoption_cell = f'<strong>{stats["adopted"]}/{stats["total"]}</strong> ({pct}%)'
            if stats["offered"] > 0:
                adoption_cell += f'<br><small style="color:#555;">{stats["offered"]} offered</small>'
        else:
            adoption_cell = '<span style="color:#aaa;">—</span>'

        html += f"""
                <tr>
                    <td><code>{priority}</code></td>
                    <td><strong>{name}</strong></td>
                    <td><code>{config.get('latest_build_id')}</code></td>
                    <td>
                        {status_badge}
                        <button class="btn-outline btn-small" hx-post='/admin/ui/groups/{name}/toggle' hx-target='#view' style='margin-left: 0.5rem;'>Toggle</button>
                    </td>
                    <td>{devices_cell}</td>
                    <td style="font-size:0.9rem;">{adoption_cell}</td>
                    <td>
                        <button class="btn-outline btn-small" hx-get='/admin/ui/groups/{name}/edit-form' hx-target='#modal-content' onclick='openModal()'>Edit</button>
                        <button class="btn-outline btn-small" hx-get='/admin/ui/groups/{name}/devices-form' hx-target='#modal-content' onclick='openModal()'>Devices</button>
                        <button class="btn-outline btn-small" hx-post='/admin/ui/groups/{name}/delete' hx-confirm='Are you sure you want to delete group "{name}"?' hx-target='#view'>Delete</button>
                    </td>
                </tr>
        """

    html += """
            </tbody>
        </table>
    </div>
    """

    html += "<button class='btn-primary' style='margin-top: 1.5rem;' hx-get='/admin/ui/groups/create-form' hx-target='#modal-content' onclick='openModal()'>+ New Group</button>"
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

@router.post("/ui/groups/{name}/remove-device", response_class=HTMLResponse)
def ui_remove_device(request: Request, name: str, serial: str = Form(...)):
    groups = load_groups()
    for g in groups:
        if g['name'] == name and serial in g['allowlist']:
            g['allowlist'].remove(serial)
    save_groups(groups)
    return ui_groups(request)

@router.post("/ui/groups/{name}/delete", response_class=HTMLResponse)
def ui_delete_group(request: Request, name: str):
    groups = load_groups()
    groups = [g for g in groups if g['name'] != name]
    save_groups(groups)
    return ui_groups(request)

@router.get("/ui/groups/create-form", response_class=HTMLResponse)
def ui_create_group_form(request: Request):
    html = """
    <form hx-post="/admin/ui/groups/create" hx-target="#view">
        <h3>Create New Update Group</h3>
        
        <div class="form-grid">
            <div class="form-group">
                <label for="group-name">Group Name <span style="color: #555;">*</span></label>
                <input type="text" id="group-name" name="name" required placeholder="e.g., internal-beta">
            </div>
            <div class="form-group">
                <label for="build-id">Build ID <span style="color: #555;">*</span></label>
                <input type="text" id="build-id" name="latest_build_id" required placeholder="e.g., v2.0.1-beta">
            </div>
        </div>
        
        <div class="form-grid">
            <div class="form-group">
                <label for="update-url">Update URL <span style="color: #555;">*</span></label>
                <input type="text" id="update-url" name="update_url" required placeholder="https://cdn.example.com/update.bin">
            </div>
            <div class="form-group">
                <label for="enabled-check">
                    <input type="checkbox" id="enabled-check" name="enabled" value="true" checked>
                    Enabled
                </label>
            </div>
        </div>
        
        <div class="form-grid">
            <div class="form-group">
                <label for="payload-offset">Payload Offset</label>
                <input type="number" id="payload-offset" name="payload_offset" value="0">
            </div>
            <div class="form-group">
                <label for="payload-size">Payload Size <span style="color: #555;">*</span></label>
                <input type="number" id="payload-size" name="payload_size" required>
            </div>
        </div>
        
        <div class="form-group">
                <label for="payload-headers">Payload Headers <span style="font-size: 0.85rem; color: var(--text-secondary);">(One per line)</span></label>
            <textarea id="payload-headers" name="payload_headers" placeholder="FILE_HASH=...
FILE_SIZE=...
METADATA_HASH=..."></textarea>
        </div>
        
        <div class="form-grid">
            <div class="form-group">
                <label for="priority">Priority</label>
                <input type="number" id="priority" name="priority" value="0" min="0">
                <small style="color:#555;">Higher = matched first when serial is in multiple groups.</small>
            </div>
        </div>

        <div class="form-group">
            <label>
                <input type="checkbox" id="all-devices-check" name="all_devices" value="true"
                       onchange="document.getElementById('allowlist-section').style.display = this.checked ? 'none' : 'block'">
                Apply to ALL devices (global fallback)
            </label>
            <small style="color:#555; display: block; margin-top: 0.25rem;">
                When enabled, any device not in a specific group will receive this update.
            </small>
        </div>

        <div id="allowlist-section" class="form-group">
                <label for="allowlist">Device Serials <span style="font-size: 0.85rem; color: var(--text-secondary);">(One per line)</span></label>
            <textarea id="allowlist" name="allowlist" placeholder="AIO-001
AIO-002
AIO-003"></textarea>
        </div>

        <div class="action-buttons">
            <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn-primary">Create Group</button>
        </div>
    </form>
    """
    return HTMLResponse(content=html)

@router.post("/ui/groups/create", response_class=HTMLResponse)
def ui_create_group(
    request: Request,
    name: str = Form(...),
    latest_build_id: str = Form(...),
    update_url: str = Form(...),
    payload_offset: int = Form(default=0),
    payload_size: int = Form(...),
    payload_headers: str = Form(default=""),
    allowlist: str = Form(default=""),
    enabled: str = Form(default="false"),
    all_devices: str = Form(default="false"),
    priority: int = Form(default=0)
):
    headers_list = [h.strip() for h in payload_headers.split("\n") if h.strip()]
    devices_list = [d.strip() for d in allowlist.split("\n") if d.strip()]

    groups = load_groups()

    new_group = {
        "name": name,
        "allowlist": devices_list,
        "all_devices": all_devices == "true",
        "priority": priority,
        "config": {
            "enabled": enabled == "true",
            "latest_build_id": latest_build_id,
            "update_url": update_url,
            "payload_offset": payload_offset,
            "payload_size": payload_size,
            "payload_headers": headers_list
        }
    }
    groups.append(new_group)
    save_groups(groups)
    return ui_groups(request)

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
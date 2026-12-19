"""Keep the Reckon Accounts desktop icon linked to its workspace sidebar."""

import frappe

LABEL = "Reckon Accounts"
ICON_URL = "/assets/reckon_accounts/images/reckon-accounts-icon.png"


def ensure_sidebar():
    """Create the rail the icon below links to.

    Nothing else creates it. The app ships ``workspace_sidebar/reckon_accounts.json`` and
    v16 syncs app-level sidebar files on migrate, but that has not happened by the time
    this runs, so on a fresh site the icon's insert fails link validation and takes the
    whole migrate down with it. Items whose targets this site lacks are dropped, as the
    shipped file is written for a full install.
    """
    if not frappe.db.exists("DocType", "Workspace Sidebar"):
        return
    from reckon_accounts.navigation import sidebar_document

    definition = sidebar_document()
    # Frappe v16 names a Workspace Sidebar from its title, which need not be the name the
    # file asks for, so look for both or a second rail gets inserted.
    if frappe.db.exists("Workspace Sidebar", definition["name"]) or frappe.db.exists(
        "Workspace Sidebar", {"title": definition.get("title")}
    ):
        return
    definition["items"] = [
        item
        for item in definition["items"]
        if item.get("type") != "Link" or frappe.db.exists(item["link_type"], item["link_to"])
    ]
    frappe.get_doc(definition).insert(ignore_permissions=True, ignore_links=True)


def execute():
    if not frappe.db.exists("DocType", "Desktop Icon"):
        return

    ensure_sidebar()
    # The icon links to the rail, so without it frappe raises LinkValidationError and the
    # migrate is aborted. Better a site with no launcher than a migrate that will not run.
    if not frappe.db.exists("Workspace Sidebar", LABEL):
        return

    meta = frappe.get_meta("Desktop Icon")
    fields = {field.fieldname for field in meta.fields}
    values = {
        "icon_type": "Link",
        "link_type": "Workspace Sidebar",
        "link_to": LABEL,
        "link": None,
        "logo_url": ICON_URL,
        "icon_image": ICON_URL,
        "hidden": 0,
        "standard": 0,
        "app": None,
        "restrict_removal": 1,
        "parent_icon": None,
        "sidebar": None,
    }
    values = {field: value for field, value in values.items() if field in fields}

    if frappe.db.exists("Desktop Icon", LABEL):
        frappe.db.set_value("Desktop Icon", LABEL, values, update_modified=False)
    else:
        frappe.get_doc({"doctype": "Desktop Icon", "label": LABEL, **values}).insert()

    frappe.cache.delete_key("desktop_icons")
    frappe.cache.delete_key("bootinfo")

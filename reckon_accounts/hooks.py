"""App registration; accounting controllers and postings remain with ERPNext."""

app_name = "reckon_accounts"
app_title = "Reckon Accounts"
app_publisher = "Reckon Technologies Ltd."
app_description = "Tally-oriented accounting reports and navigation for ERPNext"
app_logo_url = "/assets/reckon_accounts/images/reckon-accounts-icon.png"
app_icon_url = app_logo_url
app_icon_title = "Reckon Accounts"
app_icon_route = "/desk/accounts-dashboard"

add_to_apps_screen = [
    {
        "name": app_name,
        "logo": app_logo_url,
        "title": app_title,
        "route": app_icon_route,
        "desk_route": app_icon_route,
        "has_permission": "reckon_accounts.api.check_app_permission",
        "sequence_id": 20,
    }
]

required_apps = ["erpnext"]
override_doctype_class = {
    "Payment Entry": "reckon_accounts.overrides.payment_entry.PaymentEntry",
}
after_install = "reckon_accounts.access_control.setup_roles_and_permissions"
after_migrate = [
    "reckon_accounts.access_control.setup_roles_and_permissions",
    "reckon_accounts.access_control.restore_default_desktop_home_page",
    "reckon_accounts.patches.v0_1.sync_desktop_app_icon.execute",
    "reckon_accounts.payment_entry_setup.configure_payment_entry",
]

fixtures = [
    {
        "dt": "Custom Field",
        "filters": [
            [
                "name",
                "in",
                [
                    "Payment Entry-custom_voucher_subtype",
                    "Payment Entry-custom_column_break_payment_header",
                    "Payment Entry-custom_column_break_party",
                    "Payment Entry-custom_column_break_accounts",
                    "Payment Entry-custom_column_break_amount",
                    "Payment Entry-custom_column_break_writeoff",
                    "Payment Entry-custom_column_break_transaction",
                    "Payment Entry-custom_column_break_dimensions",
                    "Payment Entry-custom_column_break_more_information",
                ],
            ]
        ],
    },
    {
        "dt": "Property Setter",
        "filters": [
            [
                "name",
                "in",
                [
                    "Payment Entry-naming_series-hidden",
                    # naming_series is required with no default of its own, and frappe
                    # refuses a doctype whose field is hidden and mandatory without one.
                    "Payment Entry-naming_series-default",
                    "Payment Entry-party_section-label",
                    "Payment Entry-mode_of_payment-reqd",
                    "Payment Entry-custom_remarks-default",
                    "Payment Entry-custom_remarks-hidden",
                    "Payment Entry-remarks-depends_on",
                    "Payment Entry-remarks-hidden",
                    "Payment Entry-remarks-label",
                    "Payment Entry-remarks-read_only_depends_on",
                ],
            ]
        ],
    }
]

# Extend the standard form without changing ERPNext source files.
doctype_js = {"Payment Entry": "public/js/payment_entry.js"}

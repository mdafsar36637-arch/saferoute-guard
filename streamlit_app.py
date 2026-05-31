from __future__ import annotations

import sys
import importlib.util
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

HELPERS_PATH = ROOT_DIR / "app" / "streamlit_helpers.py"
helpers_spec = importlib.util.spec_from_file_location("saferoute_root_streamlit_helpers", HELPERS_PATH)
if helpers_spec is None or helpers_spec.loader is None:
    raise ImportError(f"Could not load Streamlit helpers from {HELPERS_PATH}")
helpers = importlib.util.module_from_spec(helpers_spec)
helpers_spec.loader.exec_module(helpers)

DEFAULT_LOCATION = helpers.DEFAULT_LOCATION
add_guardian = helpers.add_guardian
authenticate_user = helpers.authenticate_user
calculate_safety = helpers.calculate_safety
create_report = helpers.create_report
delete_guardian = helpers.delete_guardian
dashboard_data = helpers.dashboard_data
generate_routes = helpers.generate_routes
geocode_place = helpers.geocode_place
get_nearby_sos_alerts = helpers.get_nearby_sos_alerts
get_reports_for_verification = helpers.get_reports_for_verification
get_user_preferences = helpers.get_user_preferences
heatmap_points = helpers.heatmap_points
initialize_database = helpers.initialize_database
list_guardians = helpers.list_guardians
list_my_notifications = helpers.list_my_notifications
list_police = helpers.list_police
list_sos_events = helpers.list_sos_events
list_reports = helpers.list_reports
register_user = helpers.register_user
register_police_officer = helpers.register_police_officer
report_categories = helpers.report_categories
run_async = helpers.run_async
safety_modes = helpers.safety_modes
save_uploaded_file = helpers.save_uploaded_file
save_user_preferences = helpers.save_user_preferences
suggest_category = helpers.suggest_category
trigger_women_sos = helpers.trigger_women_sos
update_guardian = helpers.update_guardian
update_profile = helpers.update_profile
update_sos_case_status = helpers.update_sos_case_status
update_safety_mode = helpers.update_safety_mode
update_user_location = helpers.update_user_location
verify_police_officer = helpers.verify_police_officer
verify_report = helpers.verify_report


st.set_page_config(
    page_title="SafeRoute Guardian AI",
    page_icon="SR",
    layout="wide",
    initial_sidebar_state="expanded",
)


APP_CSS = """
<style>
.stApp { background: #f7f9fb; }
[data-testid="stSidebar"] { background: #0f172a; }
[data-testid="stSidebar"] * { color: #f8fafc; }
.sr-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
}
.sos-panel {
    border: 1px solid #fecaca;
    background: #fff7f7;
    border-radius: 8px;
    padding: 1rem;
}
.floating-sos {
    position: fixed;
    right: 1.5rem;
    bottom: 1.5rem;
    z-index: 999;
    background: #dc2626;
    color: white;
    border-radius: 999px;
    padding: 0.85rem 1.1rem;
    font-weight: 700;
    box-shadow: 0 12px 30px rgba(220, 38, 38, 0.35);
}
</style>
"""


@st.cache_resource(show_spinner=False)
def boot_database() -> bool:
    run_async(initialize_database())
    return True


def current_user() -> dict[str, Any] | None:
    return st.session_state.get("user")


def current_location() -> dict[str, Any]:
    user = current_user() or {}
    return {
        "lat": user.get("last_known_lat") or DEFAULT_LOCATION["lat"],
        "lng": user.get("last_known_lng") or DEFAULT_LOCATION["lng"],
        "label": "Current location",
    }


def metric_value(value: Any, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.1f}{suffix}"
    return f"{value}{suffix}"


def enum_text(value: Any) -> str:
    if hasattr(value, "value"):
        value = value.value
    return str(value).replace("_", " ").title()


def route_coordinates(route: dict[str, Any]) -> list[tuple[float, float]]:
    geojson = route.get("geojson") or {}
    coords = geojson.get("coordinates") or []
    return [(lat, lng) for lng, lat in coords if isinstance(lat, (int, float))]


def render_route_map(source: dict[str, Any], destination: dict[str, Any], result: dict[str, Any]):
    center = [(source["lat"] + destination["lat"]) / 2, (source["lng"] + destination["lng"]) / 2]
    fmap = folium.Map(location=center, zoom_start=13, control_scale=True)
    folium.Marker(
        [source["lat"], source["lng"]],
        popup=source.get("label", "Start"),
        tooltip="Start",
        icon=folium.Icon(color="green", icon="play"),
    ).add_to(fmap)
    folium.Marker(
        [destination["lat"], destination["lng"]],
        popup=destination.get("label", "Destination"),
        tooltip="Destination",
        icon=folium.Icon(color="red", icon="flag"),
    ).add_to(fmap)
    colors = {"safest": "green", "fastest": "blue", "shortest": "purple"}
    for key, color in colors.items():
        coords = route_coordinates(result[key])
        if coords:
            folium.PolyLine(coords, color=color, weight=5, opacity=0.75, tooltip=key.title()).add_to(fmap)
    st_folium(fmap, height=440, use_container_width=True)


def render_report_map(reports: list[Any], points: list[dict[str, Any]] | None = None):
    loc = current_location()
    fmap = folium.Map(location=[loc["lat"], loc["lng"]], zoom_start=12, control_scale=True)
    folium.Marker(
        [loc["lat"], loc["lng"]],
        popup="Current location",
        tooltip="Current location",
        icon=folium.Icon(color="green", icon="home"),
    ).add_to(fmap)
    for report in reports:
        color = "red" if enum_text(report.severity).lower() in {"critical", "high"} else "orange"
        folium.CircleMarker(
            location=[report.lat, report.lng],
            radius=7,
            popup=f"{report.title}<br>{enum_text(report.category)}<br>{enum_text(report.severity)}",
            tooltip=report.title,
            color=color,
            fill=True,
            fill_opacity=0.7,
        ).add_to(fmap)
    for point in points or []:
        folium.CircleMarker(
            location=[point["lat"], point["lng"]],
            radius=5 + point.get("weight", 0.5) * 8,
            popup=f"Heat: {point.get('category', 'risk')}",
            color="purple",
            fill=True,
            fill_opacity=0.35,
        ).add_to(fmap)
    st_folium(fmap, height=460, use_container_width=True)


def render_emergency_map(
    lat: float,
    lng: float,
    police: list[dict[str, Any]] | None = None,
    sos_cases: list[Any] | None = None,
):
    fmap = folium.Map(location=[lat, lng], zoom_start=13, control_scale=True)
    folium.Marker(
        [lat, lng],
        popup="User live location",
        tooltip="User location",
        icon=folium.Icon(color="red", icon="user"),
    ).add_to(fmap)
    for officer in police or []:
        if officer.get("lat") is None or officer.get("lng") is None:
            continue
        folium.Marker(
            [officer["lat"], officer["lng"]],
            popup=f"{officer.get('name', 'Police')}<br>{officer.get('station', '')}<br>{officer.get('distance_km', 0)} km",
            tooltip="Nearby police",
            icon=folium.Icon(color="blue", icon="shield"),
        ).add_to(fmap)
    for sos in sos_cases or []:
        folium.CircleMarker(
            [sos.lat, sos.lng],
            radius=9,
            popup=f"{sos.emergency_type}<br>{enum_text(sos.case_status)}<br>{sos.created_at:%Y-%m-%d %H:%M}",
            tooltip="Active SOS",
            color="red",
            fill=True,
            fill_opacity=0.75,
        ).add_to(fmap)
    st_folium(fmap, height=430, use_container_width=True)


def render_browser_location_panel(user_id: str):
    st.subheader("Live Location Tracking")
    st.caption("Use HTTPS or localhost for browser geolocation permission prompts.")
    components.html(
        """
        <div style="font-family:system-ui;padding:12px;border:1px solid #dbe3ef;border-radius:8px;background:#fff">
          <strong>Browser geolocation</strong>
          <div id="sr-location" style="margin-top:8px;color:#334155">Waiting for permission...</div>
        </div>
        <script>
        const out = document.getElementById("sr-location");
        function showPosition(position) {
          const c = position.coords;
          out.innerHTML = `Latitude: ${c.latitude.toFixed(6)}<br>Longitude: ${c.longitude.toFixed(6)}<br>Accuracy: ${Math.round(c.accuracy)} meters<br>Updated: ${new Date().toLocaleTimeString()}`;
        }
        function showError(error) {
          const messages = {
            1: "Location permission was denied.",
            2: "Location is unavailable.",
            3: "Location request timed out."
          };
          out.textContent = messages[error.code] || "Unable to read browser location.";
        }
        if (navigator.geolocation) {
          navigator.geolocation.getCurrentPosition(showPosition, showError, {enableHighAccuracy:true, timeout:10000});
          navigator.geolocation.watchPosition(showPosition, showError, {enableHighAccuracy:true, maximumAge:30000});
        } else {
          out.textContent = "This browser does not support geolocation.";
        }
        </script>
        """,
        height=125,
    )
    with st.form("live_location_form"):
        loc = current_location()
        lat = st.number_input("Latitude to save", value=float(loc["lat"]), format="%.6f")
        lng = st.number_input("Longitude to save", value=float(loc["lng"]), format="%.6f")
        accuracy = st.number_input("Accuracy meters", min_value=0.0, value=25.0, step=5.0)
        submitted = st.form_submit_button("Update live location", type="primary")
    if submitted:
        try:
            st.session_state["user"] = run_async(update_user_location(user_id, lat, lng, accuracy))
            st.success("Live location saved to your profile and location history.")
            st.rerun()
        except Exception as exc:
            st.error(str(exc))


def require_role(*roles: str) -> bool:
    role = (current_user() or {}).get("role", "")
    if role in roles:
        return True
    st.error("You do not have permission to access this page.")
    return False


def auth_screen():
    st.title("SafeRoute Guardian AI")
    st.caption("AI-powered civic safety, reports, safe routing, and city intelligence.")
    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", type="primary")
        if submitted:
            try:
                st.session_state["user"] = run_async(authenticate_user(email, password))
                st.session_state["user_id"] = st.session_state["user"]["id"]
                st.success("Logged in.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    with register_tab:
        with st.form("register_form"):
            full_name = st.text_input("Full name")
            email = st.text_input("Email", key="register_email")
            phone = st.text_input("Phone", key="register_phone")
            password = st.text_input("Password", type="password", key="register_password")
            submitted = st.form_submit_button("Create account", type="primary")
        if submitted:
            if len(password) < 8:
                st.error("Password must be at least 8 characters.")
                return
            try:
                st.session_state["user"] = run_async(
                    register_user(email, password, full_name, phone)
                )
                st.session_state["user_id"] = st.session_state["user"]["id"]
                st.success("Account created.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))


def sidebar_nav() -> str:
    user = current_user()
    st.sidebar.title("SafeRoute")
    st.sidebar.caption(user["full_name"])
    page = st.sidebar.radio(
        "Navigation",
        [
            "Home",
            "Emergency SOS",
            "Guardians",
            "Settings",
            "Reports",
            "New Report",
            "Safe Route Planner",
            "Safety Intelligence",
            "City Map",
            "Police Registration",
            "Admin / Police Dashboard",
        ],
    )
    st.sidebar.divider()
    safety_mode = st.sidebar.selectbox(
        "Safety mode",
        safety_modes(),
        index=safety_modes().index(user.get("safety_mode", "default")),
        format_func=enum_text,
    )
    if safety_mode != user.get("safety_mode"):
        st.session_state["user"] = run_async(update_safety_mode(user["id"], safety_mode))
        st.rerun()
    with st.sidebar.expander("Current location"):
        lat = st.number_input("Latitude", value=float(current_location()["lat"]), format="%.6f")
        lng = st.number_input("Longitude", value=float(current_location()["lng"]), format="%.6f")
        if st.button("Save location", use_container_width=True):
            st.session_state["user"] = run_async(update_user_location(user["id"], lat, lng))
            st.success("Location updated.")
            st.rerun()
    st.sidebar.markdown('<div class="floating-sos">SOS</div>', unsafe_allow_html=True)
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    return page


def home_page():
    st.title("Home Dashboard")
    user = current_user()
    data = run_async(dashboard_data(user["id"]))
    stats = data.get("stats", {})
    safety = data.get("safety", {})
    
    # Provide defaults for safety dict if keys missing
    safety.setdefault("overall_score", 75.0)
    safety.setdefault("risk_level", "moderate")
    stats.setdefault("active_reports", 0)
    stats.setdefault("critical_reports", 0)

    cols = st.columns(4)
    cols[0].metric("Safety Score", metric_value(safety.get("overall_score", 75.0), "/100"))
    cols[1].metric("Risk Level", enum_text(safety.get("risk_level", "moderate")))
    cols[2].metric("Active Reports", stats.get("active_reports", 0))
    cols[3].metric("Critical Reports", stats.get("critical_reports", 0))

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Recent Reports")
        reports = data.get("reports", [])
        if reports:
            rows = [
                {
                    "Title": report.title,
                    "Category": enum_text(report.category),
                    "Severity": enum_text(report.severity),
                    "Status": enum_text(report.status),
                    "Created": report.created_at.strftime("%Y-%m-%d %H:%M"),
                }
                for report in reports
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No reports yet.")
    with right:
        st.subheader("Predictive Alerts")
        alerts = data.get("alerts", [])
        if alerts:
            for alert in alerts[:5]:
                st.warning(f"{alert.get('zone_name', 'Alert')}: {alert.get('message', '')}")
        else:
            st.info("No active predictive alerts near your current location.")
        notifications = run_async(list_my_notifications(user["id"], unread_only=False, limit=5))
        if notifications:
            st.subheader("Notifications")
            for note in notifications:
                st.info(f"{note.title}: {note.message}")


def reports_page():
    st.title("Reports")
    reports = run_async(list_reports(current_user()["id"], limit=100))
    rows = [
        {
            "Title": report.title,
            "Category": enum_text(report.category),
            "Severity": enum_text(report.severity),
            "Status": enum_text(report.status),
            "Priority": report.priority_score,
            "Address": report.address or "",
            "Created": report.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for report in reports
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    with st.expander("Map"):
        render_report_map(reports)


def new_report_page():
    st.title("New Report")
    user = current_user()
    with st.form("new_report_form"):
        title = st.text_input("Title")
        description = st.text_area("Description", height=140)
        category = st.selectbox("Category", report_categories(), format_func=enum_text)
        address = st.text_input("Location", placeholder="Type a place, landmark, or address")
        uploaded = st.file_uploader("Attach image or video", type=["jpg", "jpeg", "png", "gif", "webp", "mp4", "mov"])
        submitted = st.form_submit_button("Submit report", type="primary")
    if submitted:
        try:
            if not title.strip() or not description.strip():
                raise ValueError("Title and description are required")
            location = run_async(geocode_place(address)) if address.strip() else current_location()
            image_url = save_uploaded_file(uploaded, user["id"]) if uploaded else None
            report = run_async(
                create_report(
                    user_id=user["id"],
                    category=category,
                    title=title,
                    description=description,
                    lat=location["lat"],
                    lng=location["lng"],
                    address=location["label"],
                    image_urls=[image_url] if image_url else [],
                )
            )
            st.success(f"Report submitted with {enum_text(report.severity)} severity.")
            if report.ai_summary:
                st.info(report.ai_summary)
        except Exception as exc:
            st.error(str(exc))
    if description:
        if st.button("Suggest category"):
            try:
                suggestion = run_async(suggest_category(description, title))
                st.info(
                    f"Suggested: {enum_text(suggestion['category'])} "
                    f"({suggestion['confidence']:.0%} confidence), "
                    f"severity {enum_text(suggestion['severity'])}"
                )
            except Exception as exc:
                st.error(str(exc))


def routes_page():
    st.title("Safe Route Planner")
    user = current_user()
    source = current_location()
    with st.form("route_form"):
        destination_query = st.text_input(
            "Destination",
            placeholder="Search a place, landmark, or address",
        )
        submitted = st.form_submit_button("Generate routes", type="primary")
    if submitted:
        try:
            destination = run_async(geocode_place(destination_query))
            result = run_async(
                generate_routes(user["id"], source, destination, user.get("safety_mode", "default"))
            )
            st.session_state["last_route"] = {
                "source": source,
                "destination": destination,
                "result": result,
            }
        except Exception as exc:
            st.error(str(exc))

    route_state = st.session_state.get("last_route")
    if route_state:
        destination = route_state["destination"]
        result = route_state["result"]
        st.caption(f"Destination: {destination['label']}")
        st.success(f"Recommended route: {enum_text(result['recommended'])}")
        cols = st.columns(3)
        for col, key in zip(cols, ["safest", "fastest", "shortest"]):
            route = result[key]
            metrics = route["metrics"]
            with col:
                st.subheader(enum_text(key))
                st.metric("Safety", metric_value(metrics["safety_score"], "/100"))
                st.write(f"{metrics['distance_km']:.2f} km")
                st.write(f"{metrics['duration_minutes']:.0f} min")
                for risk in route.get("risk_factors", [])[:3]:
                    st.caption(risk)
        render_route_map(route_state["source"], destination, result)


def safety_page():
    st.title("Safety Intelligence")
    user = current_user()
    with st.form("safety_form"):
        place = st.text_input("Place", placeholder="Leave blank to use current location")
        mode = st.selectbox(
            "Safety mode",
            safety_modes(),
            index=safety_modes().index(user.get("safety_mode", "default")),
            format_func=enum_text,
        )
        submitted = st.form_submit_button("Calculate safety", type="primary")
    if submitted:
        try:
            location = run_async(geocode_place(place)) if place.strip() else current_location()
            score = run_async(calculate_safety(user["id"], location["lat"], location["lng"], mode))
            st.session_state["last_safety"] = {"location": location, "score": score}
        except Exception as exc:
            st.error(str(exc))

    state = st.session_state.get("last_safety")
    if not state:
        location = current_location()
        score = run_async(calculate_safety(user["id"], location["lat"], location["lng"], user.get("safety_mode", "default")))
        state = {"location": location, "score": score}
    score = state.get("score", {})
    
    # Provide defaults for score dict
    score.setdefault("overall_score", 75.0)
    score.setdefault("risk_level", "moderate")
    score.setdefault("lighting_score", 75.0)
    score.setdefault("emergency_response_score", 75.0)
    score.setdefault("crime_score", 75.0)
    score.setdefault("accident_score", 75.0)
    score.setdefault("flood_score", 75.0)
    score.setdefault("isolation_score", 75.0)
    score.setdefault("construction_score", 75.0)
    score.setdefault("risk_factors", [])
    score.setdefault("recommendations", [])
    
    st.caption(state.get("location", {}).get("label", "Current location"))
    cols = st.columns(4)
    cols[0].metric("Overall", metric_value(score.get("overall_score", 75.0), "/100"))
    cols[1].metric("Risk", enum_text(score.get("risk_level", "moderate")))
    cols[2].metric("Lighting", metric_value(score.get("lighting_score", 75.0), "/100"))
    cols[3].metric("Emergency", metric_value(score.get("emergency_response_score", 75.0), "/100"))
    factors = {
        "Crime": score.get("crime_score", 75.0),
        "Accident": score.get("accident_score", 75.0),
        "Flood": score.get("flood_score", 75.0),
        "Isolation": score.get("isolation_score", 75.0),
        "Construction": score.get("construction_score", 75.0),
    }
    st.bar_chart(pd.DataFrame({"Score": factors}))
    risk_factors = score.get("risk_factors", [])
    if risk_factors:
        st.subheader("Risk Factors")
        for factor in risk_factors:
            st.warning(factor)
    recommendations = score.get("recommendations", [])
    if recommendations:
        st.subheader("Recommendations")
        for rec in recommendations:
            st.info(rec)


def city_map_page():
    st.title("City Map")
    reports = run_async(list_reports(current_user()["id"], limit=200))
    points = run_async(heatmap_points(current_user()["id"]))
    render_report_map(reports, points)


def emergency_page():
    st.title("Emergency SOS")
    user = current_user()
    loc = current_location()
    render_browser_location_panel(user["id"])

    st.markdown('<div class="sos-panel">', unsafe_allow_html=True)
    st.subheader("Women SOS")
    message = st.text_area(
        "Optional emergency message",
        placeholder="Add context for guardians and police, if you can do so safely.",
        height=90,
    )
    left, right = st.columns([1, 1])
    with left:
        if st.button("Send Women SOS Alert", type="primary", use_container_width=True):
            try:
                result = run_async(trigger_women_sos(user["id"], loc["lat"], loc["lng"], message))
                st.session_state["last_sos_result"] = result
                st.success(
                    f"Alert sent. Guardians notified: {result['guardians_notified']}; "
                    f"police nearby: {len(result['nearby_police'])}; community alerts: {result['community_notified']}."
                )
            except Exception as exc:
                st.error(str(exc))
    with right:
        if st.button("Standard SOS", use_container_width=True):
            try:
                result = run_async(trigger_women_sos(user["id"], loc["lat"], loc["lng"], message or "Emergency SOS"))
                st.session_state["last_sos_result"] = result
                st.success("Emergency alert sent.")
            except Exception as exc:
                st.error(str(exc))
    st.markdown("</div>", unsafe_allow_html=True)

    result = st.session_state.get("last_sos_result", {})
    st.subheader("Nearby Help")
    render_emergency_map(loc["lat"], loc["lng"], police=result.get("nearby_police", []))
    if result.get("location_link"):
        st.link_button("Open live location link", result["location_link"])


def guardians_page():
    st.title("Guardian List")
    user = current_user()
    guardians = run_async(list_guardians(user["id"]))

    rows = [
        {
            "Name": g.name,
            "Phone": g.phone,
            "Email": g.email or "",
            "Relationship": g.relation or "",
            "Priority": g.priority,
        }
        for g in guardians
    ]
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No guardians added yet.")

    tab_add, tab_edit = st.tabs(["Add Guardian", "Edit / Delete"])
    with tab_add:
        with st.form("add_guardian_form"):
            name = st.text_input("Name")
            phone = st.text_input("Phone number")
            email = st.text_input("Email")
            relation = st.text_input("Relationship")
            priority = st.number_input("Priority level", min_value=1, max_value=10, value=1)
            submitted = st.form_submit_button("Add guardian", type="primary")
        if submitted:
            try:
                run_async(add_guardian(user["id"], name, phone, email, relation, int(priority)))
                st.success("Guardian added.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    with tab_edit:
        if not guardians:
            st.info("Add a guardian first.")
            return
        selected = st.selectbox("Guardian", guardians, format_func=lambda g: f"{g.name} ({g.phone})")
        with st.form("edit_guardian_form"):
            name = st.text_input("Name", value=selected.name)
            phone = st.text_input("Phone number", value=selected.phone)
            email = st.text_input("Email", value=selected.email or "")
            relation = st.text_input("Relationship", value=selected.relation or "")
            priority = st.number_input("Priority level", min_value=1, max_value=10, value=int(selected.priority))
            save = st.form_submit_button("Save changes", type="primary")
        col1, col2 = st.columns([1, 3])
        if save:
            try:
                run_async(update_guardian(user["id"], str(selected.id), name, phone, email, relation, int(priority)))
                st.success("Guardian updated.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        with col1:
            if st.button("Delete", type="secondary"):
                run_async(delete_guardian(user["id"], str(selected.id)))
                st.success("Guardian deleted.")
                st.rerun()


def settings_page():
    st.title("Settings")
    user = current_user()
    pref = run_async(get_user_preferences(user["id"]))
    profile_tab, safety_tab, privacy_tab = st.tabs(["Profile", "Safety", "Privacy"])

    with profile_tab:
        with st.form("profile_form"):
            full_name = st.text_input("Full name", value=user.get("full_name", ""))
            phone = st.text_input("Phone", value=user.get("phone") or "")
            mode = st.selectbox(
                "Default safety mode",
                safety_modes(),
                index=safety_modes().index(user.get("safety_mode", "default")),
                format_func=enum_text,
            )
            submitted = st.form_submit_button("Save profile", type="primary")
        if submitted:
            try:
                st.session_state["user"] = run_async(update_profile(user["id"], full_name, phone, mode))
                st.success("Profile saved.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    with safety_tab:
        with st.form("safety_settings_form"):
            template = st.text_area("Emergency message template", value=pref.emergency_message_template, height=120)
            auto_alert = st.toggle("SOS auto-alert", value=pref.sos_auto_alert_enabled)
            guardian_alerts = st.toggle("Guardian notification", value=pref.guardian_notifications_enabled)
            radius = st.slider("Preferred emergency radius (km)", 1.0, 25.0, float(pref.preferred_emergency_radius_km), 0.5)
            submitted = st.form_submit_button("Save safety settings", type="primary")
        if submitted:
            run_async(
                save_user_preferences(
                    user["id"],
                    emergency_message_template=template,
                    sos_auto_alert_enabled=auto_alert,
                    guardian_notifications_enabled=guardian_alerts,
                    preferred_emergency_radius_km=radius,
                )
            )
            st.success("Safety settings saved.")
            st.rerun()

    with privacy_tab:
        with st.form("privacy_form"):
            location_sharing = st.toggle("Location sharing permission", value=pref.location_sharing_enabled)
            community_alerts = st.toggle("Notify nearby community users during SOS", value=pref.community_alerts_enabled)
            precise_community = st.toggle("Share precise location with community users", value=pref.share_precise_location_with_community)
            privacy_notes = st.text_area("Privacy notes", value=pref.privacy_notes or "", height=90)
            submitted = st.form_submit_button("Save privacy settings", type="primary")
        if submitted:
            run_async(
                save_user_preferences(
                    user["id"],
                    location_sharing_enabled=location_sharing,
                    community_alerts_enabled=community_alerts,
                    share_precise_location_with_community=precise_community,
                    privacy_notes=privacy_notes,
                )
            )
            st.success("Privacy settings saved.")
            st.rerun()


def police_registration_page():
    st.title("Police Registration")
    with st.form("police_registration_form"):
        name = st.text_input("Officer name")
        station = st.text_input("Police station name")
        badge = st.text_input("Badge ID")
        phone = st.text_input("Phone number")
        email = st.text_input("Email")
        station_lat = st.number_input("Station latitude", value=float(current_location()["lat"]), format="%.6f")
        station_lng = st.number_input("Station longitude", value=float(current_location()["lng"]), format="%.6f")
        radius = st.slider("Jurisdiction radius (km)", 1.0, 50.0, 10.0, 1.0)
        submitted = st.form_submit_button("Register police officer", type="primary")
    if submitted:
        try:
            result = run_async(register_police_officer(name, station, badge, phone, email, station_lat, station_lng, radius))
            st.success(f"Registration submitted. Status: {enum_text(result['status'])}.")
        except Exception as exc:
            st.error(str(exc))


def admin_police_dashboard_page():
    st.title("Admin / Police Dashboard")
    user = current_user()
    if not require_role("admin", "police", "municipal_officer", "emergency_responder"):
        st.info("Police can register from the Police Registration page. Admin approval is required before operational access.")
        return

    reports_tab, sos_tab, police_tab = st.tabs(["Report Verification", "SOS Cases", "Police"])
    with reports_tab:
        reports = run_async(get_reports_for_verification())
        if reports:
            rows = [
                {
                    "ID": str(r.id),
                    "Title": r.title,
                    "Status": "Verified" if r.is_verified else enum_text(r.status),
                    "Severity": enum_text(r.severity),
                    "Address": r.address or "",
                    "Created": r.created_at.strftime("%Y-%m-%d %H:%M"),
                }
                for r in reports
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            selected = st.selectbox("Select report", reports, format_func=lambda r: f"{r.title} - {enum_text(r.status)}")
            notes = st.text_input("Reject reason / review notes")
            cols = st.columns(3)
            if cols[0].button("Verify", type="primary", use_container_width=True):
                run_async(verify_report(str(selected.id), "verified", notes))
                st.success("Report verified. Verified reports now weigh more in safety scoring.")
                st.rerun()
            if cols[1].button("Under Review", use_container_width=True):
                run_async(verify_report(str(selected.id), "under_review", notes))
                st.success("Report marked under review.")
                st.rerun()
            if cols[2].button("Reject", use_container_width=True):
                run_async(verify_report(str(selected.id), "rejected", notes))
                st.success("Report rejected.")
                st.rerun()
            render_report_map([selected])
        else:
            st.info("No reports available.")

    with sos_tab:
        loc = current_location()
        nearby = run_async(get_nearby_sos_alerts(loc["lat"], loc["lng"], 25.0))
        cases = run_async(list_sos_events())
        st.metric("Nearby active SOS cases", len(nearby))
        if nearby:
            st.dataframe(pd.DataFrame(nearby), use_container_width=True, hide_index=True)
        if cases:
            selected = st.selectbox("Update case", cases, format_func=lambda s: f"{s.emergency_type} - {enum_text(s.case_status)} - {s.created_at:%Y-%m-%d %H:%M}")
            status = st.selectbox("Case status", ["received", "on_the_way", "resolved", "false_alarm"], format_func=enum_text)
            if st.button("Update case status", type="primary"):
                run_async(update_sos_case_status(str(selected.id), status))
                st.success("Case status updated.")
                st.rerun()
            render_emergency_map(selected.lat, selected.lng, sos_cases=[selected])
        else:
            st.info("No SOS cases recorded.")

    with police_tab:
        officers = run_async(list_police())
        if officers:
            rows = [
                {
                    "Officer": o.name,
                    "Badge": o.badge_number,
                    "Station": o.station_name or "",
                    "Phone": o.phone,
                    "Verified": o.is_verified,
                    "Status": enum_text(o.status),
                    "Radius km": o.jurisdiction_radius_km,
                }
                for o in officers
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            if user.get("role") == "admin":
                selected = st.selectbox("Officer verification", officers, format_func=lambda o: f"{o.name} ({o.badge_number})")
                cols = st.columns(2)
                if cols[0].button("Approve officer", type="primary", use_container_width=True):
                    run_async(verify_police_officer(str(selected.id), True))
                    st.success("Officer verified.")
                    st.rerun()
                if cols[1].button("Revoke verification", use_container_width=True):
                    run_async(verify_police_officer(str(selected.id), False))
                    st.success("Officer verification revoked.")
                    st.rerun()
        else:
            st.info("No police registrations yet.")


def main():
    st.markdown(APP_CSS, unsafe_allow_html=True)
    boot_database()
    if not current_user():
        auth_screen()
        return
    page = sidebar_nav()
    if page == "Home":
        home_page()
    elif page == "Emergency SOS":
        emergency_page()
    elif page == "Guardians":
        guardians_page()
    elif page == "Settings":
        settings_page()
    elif page == "Reports":
        reports_page()
    elif page == "New Report":
        new_report_page()
    elif page == "Safe Route Planner":
        routes_page()
    elif page == "Safety Intelligence":
        safety_page()
    elif page == "City Map":
        city_map_page()
    elif page == "Police Registration":
        police_registration_page()
    elif page == "Admin / Police Dashboard":
        admin_police_dashboard_page()


if __name__ == "__main__":
    main()

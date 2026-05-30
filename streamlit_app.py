from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from app.streamlit_helpers import (
    DEFAULT_LOCATION,
    authenticate_user,
    calculate_safety,
    create_report,
    dashboard_data,
    generate_routes,
    geocode_place,
    heatmap_points,
    initialize_database,
    list_reports,
    register_user,
    report_categories,
    run_async,
    safety_modes,
    save_uploaded_file,
    suggest_category,
    update_safety_mode,
    update_user_location,
)


st.set_page_config(
    page_title="SafeRoute Guardian AI",
    page_icon="SR",
    layout="wide",
    initial_sidebar_state="expanded",
)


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
            "Reports",
            "New Report",
            "Safe Route Planner",
            "Safety Intelligence",
            "City Map",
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
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    return page


def home_page():
    st.title("Home Dashboard")
    user = current_user()
    data = run_async(dashboard_data(user["id"]))
    stats = data["stats"]
    safety = data["safety"]

    cols = st.columns(4)
    cols[0].metric("Safety Score", metric_value(safety["overall_score"], "/100"))
    cols[1].metric("Risk Level", enum_text(safety["risk_level"]))
    cols[2].metric("Active Reports", stats["active_reports"])
    cols[3].metric("Critical Reports", stats["critical_reports"])

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Recent Reports")
        rows = [
            {
                "Title": report.title,
                "Category": enum_text(report.category),
                "Severity": enum_text(report.severity),
                "Status": enum_text(report.status),
                "Created": report.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for report in data["reports"]
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    with right:
        st.subheader("Predictive Alerts")
        if data["alerts"]:
            for alert in data["alerts"][:5]:
                st.warning(f"{alert['zone_name']}: {alert['message']}")
        else:
            st.info("No active predictive alerts near your current location.")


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
    score = state["score"]
    st.caption(state["location"]["label"])
    cols = st.columns(4)
    cols[0].metric("Overall", metric_value(score["overall_score"], "/100"))
    cols[1].metric("Risk", enum_text(score["risk_level"]))
    cols[2].metric("Lighting", metric_value(score["lighting_score"], "/100"))
    cols[3].metric("Emergency", metric_value(score["emergency_response_score"], "/100"))
    factors = {
        "Crime": score["crime_score"],
        "Accident": score["accident_score"],
        "Flood": score["flood_score"],
        "Isolation": score["isolation_score"],
        "Construction": score["construction_score"],
    }
    st.bar_chart(pd.DataFrame({"Score": factors}))
    if score["risk_factors"]:
        st.subheader("Risk Factors")
        for factor in score["risk_factors"]:
            st.warning(factor)
    if score["recommendations"]:
        st.subheader("Recommendations")
        for rec in score["recommendations"]:
            st.info(rec)


def city_map_page():
    st.title("City Map")
    reports = run_async(list_reports(current_user()["id"], limit=200))
    points = run_async(heatmap_points(current_user()["id"]))
    render_report_map(reports, points)


def main():
    boot_database()
    if not current_user():
        auth_screen()
        return
    page = sidebar_nav()
    if page == "Home":
        home_page()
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


if __name__ == "__main__":
    main()

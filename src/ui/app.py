"""Main Streamlit application for InfraGraphAnalytics."""

import streamlit as st
from datetime import datetime

# Page configuration
st.set_page_config(
    page_title="InfraGraphAnalytics",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    """Main application entry point."""

    # Sidebar navigation
    st.sidebar.title("InfraGraphAnalytics")
    st.sidebar.markdown("---")

    page = st.sidebar.radio(
        "Navigation",
        [
            "Dashboard",
            "Incident Analysis",
            "Change Risk Assessment",
            "Service Dependencies",
            "Capacity Analysis",
            "Anomaly Detection",
            "Knowledge Search",
            "Settings",
        ],
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        """
        **Quick Stats**
        - CIs: Loading...
        - Open Incidents: Loading...
        - Pending Changes: Loading...
        """
    )

    # Route to appropriate page
    if page == "Dashboard":
        render_dashboard()
    elif page == "Incident Analysis":
        render_incident_analysis()
    elif page == "Change Risk Assessment":
        render_change_risk()
    elif page == "Service Dependencies":
        render_service_dependencies()
    elif page == "Capacity Analysis":
        render_capacity_analysis()
    elif page == "Anomaly Detection":
        render_anomaly_detection()
    elif page == "Knowledge Search":
        render_knowledge_search()
    elif page == "Settings":
        render_settings()


def render_dashboard():
    """Render main dashboard."""
    st.title("Infrastructure Analytics Dashboard")

    # Top metrics row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Active CIs",
            value="20",
            delta="2 new this week",
        )

    with col2:
        st.metric(
            label="Open Incidents",
            value="2",
            delta="-3 from yesterday",
            delta_color="inverse",
        )

    with col3:
        st.metric(
            label="Pending Changes",
            value="3",
            delta="1 high risk",
            delta_color="off",
        )

    with col4:
        st.metric(
            label="Avg MTTR (24h)",
            value="75 min",
            delta="-15 min",
            delta_color="inverse",
        )

    st.markdown("---")

    # Two column layout
    left_col, right_col = st.columns([2, 1])

    with left_col:
        st.subheader("Recent Incidents")

        # Sample incident data
        incidents_data = [
            {"number": "INC0001242", "title": "Database replication lag exceeding 30 seconds", "severity": "SEV3", "status": "Open"},
            {"number": "INC0001241", "title": "Mobile app API latency spikes", "severity": "SEV3", "status": "Investigating"},
            {"number": "INC0001240", "title": "Notification delays affecting order confirmations", "severity": "SEV3", "status": "Resolved"},
        ]

        for inc in incidents_data:
            severity_color = {"SEV1": "red", "SEV2": "orange", "SEV3": "yellow", "SEV4": "green"}.get(inc["severity"], "gray")
            status_color = {"Open": "red", "Investigating": "orange", "Resolved": "green"}.get(inc["status"], "gray")

            st.markdown(f"""
            **{inc['number']}** - {inc['title']}
            - Severity: :{severity_color}[{inc['severity']}] | Status: :{status_color}[{inc['status']}]
            """)

    with right_col:
        st.subheader("Critical CIs")
        st.markdown("""
        - 🔴 **prod-postgres-primary** (Critical)
        - 🔴 **prod-alb-main** (Critical)
        - 🔴 **prod-eks-cluster** (Critical)
        - 🟡 **payment-service** (High)
        - 🟡 **ecommerce-api** (High)
        """)

    st.markdown("---")

    # Service Health Overview
    st.subheader("Service Health Overview")

    services = [
        {"name": "customer-portal", "status": "Healthy", "uptime": "99.9%"},
        {"name": "admin-dashboard", "status": "Healthy", "uptime": "99.8%"},
        {"name": "mobile-api", "status": "Degraded", "uptime": "98.5%"},
    ]

    cols = st.columns(len(services))
    for i, svc in enumerate(services):
        with cols[i]:
            status_emoji = "✅" if svc["status"] == "Healthy" else "⚠️"
            st.markdown(f"""
            ### {status_emoji} {svc['name']}
            - Status: {svc['status']}
            - Uptime: {svc['uptime']}
            """)


def render_incident_analysis():
    """Render incident analysis page."""
    st.title("Incident Root Cause Analysis")

    st.markdown("""
    Use AI-powered analysis to investigate incidents, find root causes,
    and get resolution recommendations based on historical data.
    """)

    # Incident input
    st.subheader("Describe the Incident")

    incident_description = st.text_area(
        "Incident Description",
        placeholder="E.g., Production database connection pool exhausted causing API timeouts...",
        height=100,
    )

    col1, col2 = st.columns(2)

    with col1:
        affected_ci = st.selectbox(
            "Affected CI (optional)",
            ["", "prod-postgres-primary", "prod-redis-cluster", "ecommerce-api", "payment-service"],
        )

    with col2:
        severity = st.selectbox("Severity", ["SEV1", "SEV2", "SEV3", "SEV4"])

    if st.button("Analyze Incident", type="primary"):
        if incident_description:
            with st.spinner("Running AI analysis..."):
                # In production, this would call the actual agent
                st.success("Analysis complete!")

                st.markdown("---")

                # Display mock results
                st.subheader("Analysis Results")

                tab1, tab2, tab3 = st.tabs(["Root Cause", "Similar Incidents", "Recommendations"])

                with tab1:
                    st.markdown("""
                    ### Likely Root Cause

                    Based on the dependency graph and historical patterns:

                    1. **Primary Candidate:** Connection pool exhaustion in PostgreSQL
                       - Confidence: 85%
                       - Evidence: 3 similar incidents in past 30 days

                    2. **Secondary Candidate:** Memory pressure on database server
                       - Confidence: 60%
                       - Evidence: Recent spike in memory metrics

                    ### Blast Radius
                    - **8 CIs** potentially affected
                    - **3 services** may experience degradation
                    - **Critical impact** on customer-portal
                    """)

                with tab2:
                    st.markdown("""
                    ### Similar Past Incidents

                    | Incident | Title | Resolution | Similarity |
                    |----------|-------|------------|------------|
                    | INC0001234 | Database connection pool exhaustion | Increased pool size, added timeouts | 92% |
                    | INC0001201 | API timeouts during peak traffic | Optimized queries, added caching | 78% |
                    | INC0001198 | Database performance degradation | Index optimization | 71% |
                    """)

                with tab3:
                    st.markdown("""
                    ### Recommended Actions

                    **Immediate:**
                    1. Check current connection pool utilization
                    2. Identify long-running queries using `pg_stat_activity`
                    3. Terminate blocking sessions if necessary

                    **Short-term:**
                    1. Increase connection pool limit
                    2. Add query timeout for non-critical applications
                    3. Move analytics queries to read replica

                    **Prevention:**
                    1. Set up alerting for pool > 80% utilization
                    2. Implement connection pooling (PgBouncer)
                    3. Regular query performance review
                    """)
        else:
            st.warning("Please describe the incident first.")


def render_change_risk():
    """Render change risk assessment page."""
    st.title("Change Risk Assessment")

    st.markdown("""
    Assess the risk of proposed changes using graph-based dependency analysis
    and historical incident data.
    """)

    st.subheader("Change Details")

    change_title = st.text_input("Change Title", placeholder="E.g., Upgrade PostgreSQL to 15.4")

    change_description = st.text_area(
        "Change Description",
        placeholder="Describe what will be changed and why...",
        height=100,
    )

    affected_cis = st.multiselect(
        "Affected CIs",
        ["prod-postgres-primary", "prod-postgres-replica", "ecommerce-api", "payment-service", "prod-redis-cluster"],
    )

    col1, col2 = st.columns(2)
    with col1:
        change_type = st.selectbox("Change Type", ["Normal", "Standard", "Emergency"])
    with col2:
        scheduled_date = st.date_input("Scheduled Date")

    if st.button("Assess Risk", type="primary"):
        if change_title and affected_cis:
            with st.spinner("Analyzing risk..."):
                st.success("Risk assessment complete!")

                st.markdown("---")

                # Risk score display
                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric("Risk Score", "72/100", delta="High Risk")

                with col2:
                    st.metric("Blast Radius", "12 CIs", delta="3 services affected")

                with col3:
                    st.metric("Historical Success", "85%", delta="Based on 7 similar changes")

                st.markdown("---")

                st.subheader("Risk Factors")

                st.markdown("""
                | Factor | Impact | Details |
                |--------|--------|---------|
                | CI Criticality | High | Primary database is critical |
                | Dependency Count | Medium | 8 CIs depend on this |
                | Historical Incidents | Medium | 3 incidents in past 90 days |
                | Service Impact | High | customer-portal affected |
                """)

                st.subheader("Recommendation")
                st.warning("""
                **HIGH RISK** - This change requires:
                1. Senior stakeholder approval
                2. Scheduled during maintenance window (2 AM - 4 AM)
                3. Rollback plan tested and ready
                4. On-call DBA available during change
                """)
        else:
            st.warning("Please provide change title and select affected CIs.")


def render_service_dependencies():
    """Render service dependency visualization."""
    st.title("Service Dependency Map")

    st.markdown("""
    Visualize and explore infrastructure dependencies.
    """)

    selected_service = st.selectbox(
        "Select Service",
        ["customer-portal", "admin-dashboard", "mobile-api"],
    )

    st.subheader(f"Dependency Tree: {selected_service}")

    # Mock dependency tree
    st.markdown("""
    ```
    customer-portal
    ├── prod-alb-main (Load Balancer)
    │   ├── prod-web-server-01 (Server)
    │   └── prod-web-server-02 (Server)
    ├── ecommerce-api (Application)
    │   ├── prod-postgres-primary (Database) [CRITICAL]
    │   ├── prod-redis-cluster (Cache)
    │   ├── payment-service (Application)
    │   │   └── prod-postgres-primary (Database)
    │   ├── inventory-service (Application)
    │   └── search-service (Application)
    │       └── prod-elasticsearch (Database)
    └── cloudfront-distribution (CDN)
    ```
    """)

    st.subheader("Dependency Statistics")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Dependencies", "12")
    with col2:
        st.metric("Critical CIs", "3")
    with col3:
        st.metric("Max Depth", "4 levels")


def render_capacity_analysis():
    """Render capacity analysis page."""
    st.title("Capacity & Saturation Analysis")

    selected_ci = st.selectbox(
        "Select CI",
        ["prod-postgres-primary", "prod-redis-cluster", "prod-web-server-01"],
    )

    st.subheader(f"Resource Utilization: {selected_ci}")

    # Mock metrics
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("CPU Utilization", "85%", delta="+5%", delta_color="inverse")
    with col2:
        st.metric("Memory Usage", "72%", delta="+3%", delta_color="inverse")
    with col3:
        st.metric("Connections", "168/200", delta="+23")

    st.subheader("Trend Analysis (24h)")

    st.line_chart(
        data={
            "CPU": [45, 42, 38, 35, 48, 62, 71, 78, 82, 85],
            "Memory": [55, 54, 53, 52, 58, 62, 65, 68, 70, 72],
        },
    )

    st.subheader("Risk Assessment")

    st.warning("""
    **HIGH RISK** - CPU utilization at 85%

    **Recommendation:** Plan capacity increase within 24-48 hours.

    **Affected Services:**
    - customer-portal
    - admin-dashboard
    - mobile-api
    """)


def render_anomaly_detection():
    """Render anomaly detection page."""
    st.title("Anomaly & Drift Detection")

    if st.button("Run Anomaly Scan", type="primary"):
        with st.spinner("Scanning infrastructure..."):
            st.success("Scan complete!")

            st.subheader("Findings")

            tab1, tab2, tab3 = st.tabs(["Orphaned CIs", "Zombie Services", "Configuration Drift"])

            with tab1:
                st.markdown("""
                **No orphaned CIs detected.**

                All configuration items have proper relationships.
                """)

            with tab2:
                st.markdown("""
                **1 potentially inactive service detected:**

                | Service | Last Incident | Last Change | Recommendation |
                |---------|---------------|-------------|----------------|
                | legacy-api | 90+ days ago | 120+ days ago | Review for decommissioning |
                """)

            with tab3:
                st.markdown("""
                **No configuration drift detected.**

                Current graph state matches baseline from 7 days ago.
                """)


def render_knowledge_search():
    """Render knowledge search page."""
    st.title("Knowledge Search")

    search_query = st.text_input(
        "Search",
        placeholder="Search incidents, resolutions, CIs...",
    )

    search_type = st.radio(
        "Search Type",
        ["All", "Incidents", "Resolutions", "Configuration Items"],
        horizontal=True,
    )

    if search_query:
        st.markdown("---")
        st.subheader(f"Results for: '{search_query}'")

        st.markdown("""
        ### Incidents (3 results)

        1. **INC0001234** - Database connection pool exhaustion
           - Similarity: 92% | Resolved | Root Cause: Connection pool misconfiguration

        2. **INC0001201** - API timeouts during peak traffic
           - Similarity: 78% | Resolved | Root Cause: Query performance

        ### Resolutions (2 results)

        1. **From INC0001234** - Increased pool size and added query timeouts
           - Similarity: 92%

        2. **From INC0001201** - Optimized queries and added connection pooling
           - Similarity: 78%
        """)


def render_settings():
    """Render settings page."""
    st.title("Settings")

    st.subheader("Database Connections")

    col1, col2 = st.columns(2)

    with col1:
        st.text_input("PostgreSQL Host", value="localhost")
        st.text_input("PostgreSQL Port", value="5432")
        st.text_input("PostgreSQL Database", value="infragraph")

    with col2:
        st.text_input("Neo4j URI", value="bolt://localhost:7687")
        st.text_input("Neo4j User", value="neo4j")
        st.text_input("Neo4j Password", type="password")

    st.subheader("LLM Configuration")

    use_local = st.checkbox("Use Local LLM (Ollama)")

    if use_local:
        st.text_input("Ollama URL", value="http://localhost:11434")
        st.selectbox("Model", ["llama2", "mistral", "codellama"])
    else:
        st.text_input("OpenAI API Key", type="password")
        st.selectbox("Model", ["gpt-4-turbo-preview", "gpt-4", "gpt-3.5-turbo"])

    st.subheader("Data Management")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Load Sample Data"):
            st.info("Loading sample data...")

    with col2:
        if st.button("Sync to Neo4j"):
            st.info("Syncing data to Neo4j...")

    if st.button("Generate Embeddings"):
        st.info("Generating embeddings (this may take a few minutes)...")


if __name__ == "__main__":
    main()

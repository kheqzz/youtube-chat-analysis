"""
YouTube Live Chat Replay Dashboard

Streamlit dashboard untuk visualisasi dan analisis data chat YouTube Live.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import json
import os
from datetime import datetime
import numpy as np

# Set page config
st.set_page_config(
    page_title="YouTube Chat Analysis Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Title
st.title("📊 YouTube Live Chat Replay Dashboard")
st.markdown("""
Dashboard untuk analisis sentimen dan visualisasi data chat YouTube Live.
""")

# Data directories
DATA_DIR = Path("data")
RAW_DATA_FILE = DATA_DIR / "raw" / "chat_data.jsonl"
ALL_EVENTS_CSV = DATA_DIR / "processed" / "chat_all.csv"
TEXT_EVENTS_CSV = DATA_DIR / "processed" / "chat_text.csv"
VALIDATION_REPORT_FILE = DATA_DIR / "metadata" / "validation_report.json"
EXPORT_DIR = DATA_DIR / "metadata" / "exports"


@st.cache_data
def load_all_events():
    """Load all events dataset."""
    if ALL_EVENTS_CSV.exists():
        return pd.read_csv(ALL_EVENTS_CSV)
    return pd.DataFrame()


@st.cache_data
def load_text_events():
    """Load text events dataset."""
    if TEXT_EVENTS_CSV.exists():
        return pd.read_csv(TEXT_EVENTS_CSV)
    return pd.DataFrame()


@st.cache_data
def load_validation_report():
    """Load validation report."""
    if VALIDATION_REPORT_FILE.exists():
        with open(VALIDATION_REPORT_FILE, 'r') as f:
            return json.load(f)
    return {}


@st.cache_data
def load_exports():
    """Load export files."""
    exports = {}
    
    if EXPORT_DIR.exists():
        # Summary statistics
        summary_file = EXPORT_DIR / "summary_statistics.json"
        if summary_file.exists():
            with open(summary_file, 'r') as f:
                exports['summary'] = json.load(f)
        
        # EDA files
        eda_dir = EXPORT_DIR / "eda"
        if eda_dir.exists():
            exports['eda'] = {}
            for file in eda_dir.glob("*.csv"):
                try:
                    df = pd.read_csv(file)
                    exports['eda'][file.stem] = df
                except:
                    pass
    
    return exports


def create_sidebar():
    """Create sidebar with controls."""
    with st.sidebar:
        st.header("📋 Dataset Status")
        
        # Dataset status
        all_exists = ALL_EVENTS_CSV.exists()
        text_exists = TEXT_EVENTS_CSV.exists()
        valid_exists = VALIDATION_REPORT_FILE.exists()
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("All Events", 
                     "✅ Ready" if all_exists else "❌ Missing",
                     delta=None)
        with col2:
            st.metric("Text Events", 
                     "✅ Ready" if text_exists else "❌ Missing",
                     delta=None)
        
        if valid_exists:
            report = load_validation_report()
            summary = report.get('summary', {})
            status = summary.get('overall_status', 'UNKNOWN')
            
            if status == 'PASS':
                st.success("✅ Validation: PASS")
            elif status == 'WARNING':
                st.warning("⚠️ Validation: WARNING")
            else:
                st.error("❌ Validation: FAIL")
        
        st.divider()
        
        # Analysis controls
        st.header("🔧 Analysis Settings")
        
        time_bin = st.selectbox(
            "Time Bin Size",
            ["1 minute", "5 minutes", "15 minutes", "30 minutes", "1 hour"],
            index=1
        )
        
        top_n_users = st.slider("Top N Users", 5, 50, 10)
        
        message_length_filter = st.slider(
            "Min Message Length", 0, 100, 5
        )
        
        return {
            'time_bin': time_bin,
            'top_n_users': top_n_users,
            'min_message_length': message_length_filter
        }


def display_dataset_overview(df_all, df_text, exports):
    """Display dataset overview."""
    st.header("📈 Dataset Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Messages", len(df_all))
    
    with col2:
        if not df_all.empty and 'message' in df_text.columns:
            text_messages = len(df_text[df_text['message'].astype(str).str.len() > 0])
            st.metric("Text Messages", text_messages)
        else:
            text_messages = 0
        st.metric("Text Messages", text_messages)
    
    with col3:
        if not df_all.empty and 'author_name' in df_all.columns:
            unique_users = df_all['author_name'].nunique()
            st.metric("Unique Users", unique_users)
        else:
            st.metric("Unique Users", 0)
    
    with col4:
        if not df_all.empty and 'timestamp' in df_all.columns:
            duration = (df_all['timestamp'].max() - df_all['timestamp'].min()) / 60000
            st.metric("Duration (min)", f"{duration:.1f}")
        else:
            st.metric("Duration (min)", 0)
    
    # Dataset summary
    with st.expander("📋 Dataset Details"):
        if not df_all.empty:
            st.dataframe(df_all.head(), use_container_width=True)
            
            col1, col2 = st.columns(2)
            with col1:
                st.write("**Columns:**")
                st.write(list(df_all.columns))
            
            with col2:
                st.write("**Data Types:**")
                dtypes = df_all.dtypes.reset_index()
                dtypes.columns = ['Column', 'Type']
                st.dataframe(dtypes, use_container_width=True, hide_index=True)


def display_message_analysis(df_text, controls):
    """Display message analysis."""
    st.header("💬 Message Analysis")
    
    if df_text.empty:
        st.warning("No text messages available for analysis")
        return
    
    # Filter by message length
    df_filtered = df_text[df_text['message'].str.len() >= controls['min_message_length']]
    
    if df_filtered.empty:
        st.warning("No messages meet the length criteria")
        return
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Message length distribution
        st.subheader("Message Length Distribution")
        df_filtered['message_length'] = df_filtered['message'].str.len()
        
        fig = px.histogram(
            df_filtered,
            x='message_length',
            nbins=20,
            title="Distribution of Message Lengths"
        )
        fig.update_layout(
            xaxis_title="Message Length (characters)",
            yaxis_title="Count",
            showlegend=False
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Top message senders
        st.subheader(f"Top {controls['top_n_users']} Users")
        
        if 'author_name' in df_filtered.columns:
            top_users = df_filtered['author_name'].value_counts().head(controls['top_n_users'])
            
            fig = px.bar(
                x=top_users.values,
                y=top_users.index,
                orientation='h',
                title=f"Top {controls['top_n_users']} Active Users"
            )
            fig.update_layout(
                xaxis_title="Message Count",
                yaxis_title="User",
                yaxis={'categoryorder': 'total ascending'},
                showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True)
    
    # Message preview
    with st.expander("📝 Sample Messages"):
        sample_messages = df_filtered.sample(min(10, len(df_filtered)))[['message', 'author_name', 'timestamp']]
        
        # Convert timestamp to readable format
        sample_messages['time'] = pd.to_datetime(sample_messages['timestamp'], unit='ms')
        sample_messages = sample_messages[['time', 'author_name', 'message']]
        
        st.dataframe(sample_messages, use_container_width=True, hide_index=True)


def display_temporal_analysis(df_all, controls):
    """Display temporal analysis."""
    st.header("⏰ Temporal Analysis")
    
    if df_all.empty:
        st.warning("No data available for temporal analysis")
        return
    
    if 'timestamp' not in df_all.columns:
        st.warning("Timestamp column not found")
        return
    
    # Convert timestamp to datetime
    df_temp = df_all.copy()
    df_temp['datetime'] = pd.to_datetime(df_temp['timestamp'], unit='ms')
    
    # Parse time bin
    bin_map = {
        "1 minute": "1min",
        "5 minutes": "5min",
        "15 minutes": "15min",
        "30 minutes": "30min",
        "1 hour": "1H"
    }
    time_bin = bin_map[controls['time_bin']]
    
    # Resample by time bin
    df_temp.set_index('datetime', inplace=True)
    message_counts = df_temp.resample(time_bin).size()
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Message frequency over time
        st.subheader("Message Frequency Over Time")
        
        fig = px.line(
            x=message_counts.index,
            y=message_counts.values,
            title=f"Messages per {controls['time_bin']}"
        )
        fig.update_layout(
            xaxis_title="Time",
            yaxis_title="Message Count",
            showlegend=False
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Hourly distribution
        st.subheader("Hourly Distribution")
        
        df_temp['hour'] = df_temp.index.hour
        hourly_counts = df_temp.groupby('hour').size()
        
        fig = px.bar(
            x=hourly_counts.index,
            y=hourly_counts.values,
            title="Messages by Hour of Day"
        )
        fig.update_layout(
            xaxis_title="Hour (24h)",
            yaxis_title="Message Count",
            showlegend=False,
            xaxis={'tickmode': 'linear', 'dtick': 1}
        )
        st.plotly_chart(fig, use_container_width=True)
    
    # Event type timeline
    with st.expander("📊 Event Type Timeline"):
        if 'message_type' in df_all.columns:
            event_timeline = df_temp.groupby([pd.Grouper(freq=time_bin), 'message_type']).size().unstack(fill_value=0)
            
            fig = px.line(
                event_timeline,
                title="Event Types Over Time"
            )
            fig.update_layout(
                xaxis_title="Time",
                yaxis_title="Count",
                legend_title="Event Type"
            )
            st.plotly_chart(fig, use_container_width=True)


def display_event_analysis(df_all):
    """Display event type analysis."""
    st.header("🎯 Event Type Analysis")
    
    if df_all.empty:
        st.warning("No event data available")
        return
    
    if 'message_type' not in df_all.columns:
        st.warning("Message type column not found")
        return
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Event type distribution
        st.subheader("Event Type Distribution")
        
        event_counts = df_all['message_type'].value_counts()
        
        fig = px.pie(
            values=event_counts.values,
            names=event_counts.index,
            title="Event Type Distribution"
        )
        fig.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Super chat analysis (if available)
        st.subheader("Super Chat Analysis")
        
        if 'amount' in df_all.columns and 'currency' in df_all.columns:
            superchat_df = df_all[df_all['amount'] > 0]
            
            if not superchat_df.empty:
                # Total super chat amount
                total_amount = superchat_df['amount'].sum()
                avg_amount = superchat_df['amount'].mean()
                
                st.metric("Total Super Chat Amount", f"${total_amount:.2f}")
                st.metric("Average Super Chat", f"${avg_amount:.2f}")
                
                # Top super chat users
                top_donors = superchat_df.groupby('author_name')['amount'].sum().sort_values(ascending=False).head(10)
                
                fig = px.bar(
                    x=top_donors.values,
                    y=top_donors.index,
                    orientation='h',
                    title="Top 10 Super Chat Donors"
                )
                fig.update_layout(
                    xaxis_title="Total Amount ($)",
                    yaxis_title="Donor",
                    yaxis={'categoryorder': 'total ascending'},
                    showlegend=False
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No super chat data available")
        else:
            st.info("Super chat fields not found in dataset")


def display_validation_report(report):
    """Display validation report."""
    st.header("✅ Data Validation Report")
    
    if not report:
        st.warning("No validation report found")
        return
    
    summary = report.get('summary', {})
    checks = report.get('checks', {})
    errors = report.get('errors', [])
    warnings = report.get('warnings', [])
    
    # Overall status
    status = summary.get('overall_status', 'UNKNOWN')
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if status == 'PASS':
            st.success("✅ PASS")
        elif status == 'WARNING':
            st.warning("⚠️ WARNING")
        else:
            st.error("❌ FAIL")
    
    with col2:
        st.metric("Errors", summary.get('total_errors', 0))
    
    with col3:
        st.metric("Warnings", summary.get('total_warnings', 0))
    
    # Detailed checks
    with st.expander("🔍 Detailed Validation Checks"):
        for check_name, check_result in checks.items():
            st.subheader(f"Check: {check_name}")
            
            if isinstance(check_result, dict):
                for key, value in check_result.items():
                    if isinstance(value, (int, float, str, bool)):
                        st.write(f"**{key}**: {value}")
            else:
                st.write(f"Result: {check_result}")
    
    # Issues
    if errors:
        with st.expander("❌ Errors", expanded=True):
            for error in errors:
                st.error(error)
    
    if warnings:
        with st.expander("⚠️ Warnings", expanded=True):
            for warning in warnings:
                st.warning(warning)


def display_export_data(exports):
    """Display export data."""
    st.header("📊 Export Data Analysis")
    
    if not exports:
        st.info("No export data available. Run the export pipeline first.")
        return
    
    # Summary statistics
    if 'summary' in exports:
        summary = exports['summary']
        st.subheader("Summary Statistics")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("All Events", summary.get('dataset_sizes', {}).get('all_events', 0))
        
        with col2:
            st.metric("Text Events", summary.get('dataset_sizes', {}).get('text_events', 0))
        
        with col3:
            unique_users = summary.get('top_users', {}).get('total_unique_users', 0)
            st.metric("Unique Users", unique_users)
    
    # EDA data
    if 'eda' in exports and exports['eda']:
        st.subheader("Exploratory Data Analysis")
        
        eda_tabs = st.tabs(list(exports['eda'].keys()))
        
        for i, (eda_name, df) in enumerate(exports['eda'].items()):
            with eda_tabs[i]:
                st.write(f"**{eda_name}** ({len(df)} rows)")
                
                # Show basic statistics
                st.write("**Basic Statistics:**")
                st.dataframe(df.describe(), use_container_width=True)
                
                # Show data preview
                st.write("**Data Preview:**")
                st.dataframe(df.head(), use_container_width=True, hide_index=True)


def display_dashboard_info():
    """Display dashboard information and instructions."""
    st.header("ℹ️ Dashboard Information")
    
    st.markdown("""
    ### About This Dashboard
    
    This dashboard provides visualization and analysis tools for YouTube Live Chat Replay data.
    
    ### Features:
    
    1. **Dataset Overview** - Basic statistics and data preview
    2. **Message Analysis** - Text analysis and user activity
    3. **Temporal Analysis** - Time-based patterns and trends
    4. **Event Analysis** - Event type distribution and super chat analysis
    5. **Validation Report** - Data quality and integrity checks
    6. **Export Data** - Advanced analysis and statistics
    
    ### How to Use:
    
    1. Run the YouTube Chat Scraper pipeline to collect data
    2. Ensure data files are in the correct directories:
       - `data/processed/chat_all.csv`
       - `data/processed/chat_text.csv`
       - `data/metadata/validation_report.json`
    3. Use the sidebar controls to adjust analysis parameters
    4. Explore different tabs and expand sections for detailed views
    
    ### Notes:
    
    - Some features require specific data columns (e.g., `timestamp`, `message_type`)
    - Missing data will show appropriate warnings
    - Analysis settings can be adjusted in the sidebar
    """)
    
    # Show file status
    st.subheader("📁 File Status")
    
    files = [
        ("All Events CSV", ALL_EVENTS_CSV),
        ("Text Events CSV", TEXT_EVENTS_CSV),
        ("Validation Report", VALIDATION_REPORT_FILE),
    ]
    
    for file_name, file_path in files:
        exists = file_path.exists()
        status = "✅ Found" if exists else "❌ Missing"
        st.write(f"**{file_name}**: {status}")
        
        if exists:
            try:
                size = file_path.stat().st_size
                st.write(f"  Size: {size:,} bytes")
            except:
                pass


def main():
    """Main dashboard function."""
    # Load data
    df_all = load_all_events()
    df_text = load_text_events()
    report = load_validation_report()
    exports = load_exports()
    
    # Create sidebar
    controls = create_sidebar()
    
    # Create tabs
    tabs = st.tabs([
        "📊 Overview",
        "💬 Messages", 
        "⏰ Timeline",
        "🎯 Events",
        "✅ Validation",
        "📊 Exports",
        "ℹ️ Info"
    ])
    
    # Tab 1: Overview
    with tabs[0]:
        display_dataset_overview(df_all, df_text, exports)
    
    # Tab 2: Message Analysis
    with tabs[1]:
        display_message_analysis(df_text, controls)
    
    # Tab 3: Temporal Analysis
    with tabs[2]:
        display_temporal_analysis(df_all, controls)
    
    # Tab 4: Event Analysis
    with tabs[3]:
        display_event_analysis(df_all)
    
    # Tab 5: Validation Report
    with tabs[4]:
        display_validation_report(report)
    
    # Tab 6: Export Data
    with tabs[5]:
        display_export_data(exports)
    
    # Tab 7: Information
    with tabs[6]:
        display_dashboard_info()
    
    # Footer
    st.divider()
    st.markdown("""
    <div style="text-align: center; color: #666; font-size: 0.9em;">
    YouTube Live Chat Replay Dashboard • Built with Streamlit • Data refreshed on page load
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()

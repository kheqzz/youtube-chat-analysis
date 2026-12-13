"""
YouTube Live Chat Replay Dashboard

Streamlit dashboard untuk visualisasi, scraping, dan download data chat YouTube Live.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import json
import os
import subprocess
import tempfile
import io
import zipfile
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
Dashboard untuk analisis sentimen, visualisasi, **scraping**, dan **download** data chat YouTube Live.
""")

# Data directories
DATA_DIR = Path("data")
RAW_DATA_FILE = DATA_DIR / "raw" / "chat_data.jsonl"
ALL_EVENTS_CSV = DATA_DIR / "processed" / "chat_all.csv"
TEXT_EVENTS_CSV = DATA_DIR / "processed" / "chat_text.csv"
VALIDATION_REPORT_FILE = DATA_DIR / "metadata" / "validation_report.json"
EXPORT_DIR = DATA_DIR / "metadata" / "exports"


# ============================================================================
# SCRAPING FUNCTIONS
# ============================================================================

def run_scraper(url, max_messages=None, cookies_file=None):
    """Run YouTube chat scraper from dashboard."""
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    cmd = ["python3", "main.py", "scrape", "--url", url]
    if max_messages:
        cmd.extend(["--max-messages", str(max_messages)])
    if cookies_file:
        cmd.extend(["--cookies-file", cookies_file])
    
    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True
        )
        
        line_count = 0
        for line in iter(process.stdout.readline, ''):
            line_count += 1
            progress_bar.progress(min(line_count * 2, 95))
            if 'Total messages:' in line:
                status_text.text(line.strip())
        
        process.wait()
        progress_bar.progress(100)
        
        if process.returncode == 0:
            status_text.success("✅ Scraping completed!")
            return True, process.stdout.read()
        else:
            status_text.error(f"❌ Scraping failed with code {process.returncode}")
            return False, process.stderr.read()
    
    except Exception as e:
        status_text.error(f"❌ Error: {str(e)}")
        return False, str(e)


def check_youtube_url(url):
    """Validate YouTube URL format."""
    import re
    youtube_patterns = [
        r'(?:https?:\/\/)?(?:www\.)?youtube\.com\/watch\?v=',
        r'(?:https?:\/\/)?(?:www\.)?youtube\.com\/live\?',
        r'(?:https?:\/\/)?(?:www\.)?youtu\.be\?',
    ]
    
    for pattern in youtube_patterns:
        if re.search(pattern, url):
            return True
    return False


def download_files(filename, file_path):
    """Download a file from the server."""
    if file_path.exists():
        with open(file_path, 'rb') as f:
            data = f.read()
        return data
    return None


def create_download_link(filename, file_path, file_type="file"):
    """Create a download link for a file."""
    data = download_files(filename, file_path)
    if data:
        if file_type == "csv":
            return st.download_button(
                label=f"📥 Download {filename}",
                data=data,
                file_name=filename,
                mime="text/csv"
            )
        elif file_type == "jsonl":
            return st.download_button(
                label=f"📥 Download {filename}",
                data=data,
                file_name=filename,
                mime="application/json"
            )
        elif file_type == "json":
            return st.download_button(
                label=f"📥 Download {filename}",
                data=data,
                file_name=filename,
                mime="application/json"
            )
        else:
            return st.download_button(
                label=f"📥 Download {filename}",
                data=data,
                file_name=filename
            )
    else:
        st.warning(f"File {filename} not found. Run the pipeline first.")
        return None


def display_scraping_section():
    """Display scraping section in dashboard."""
    st.header("🔽 YouTube Chat Scraper")
    
    # URL input
    youtube_url = st.text_input(
        "YouTube Live Chat Replay URL",
        placeholder="https://www.youtube.com/watch?v=VIDEO_ID"
    )
    
    # URL validation
    if youtube_url:
        if check_youtube_url(youtube_url):
            st.success("✅ Valid YouTube URL detected")
        else:
            st.warning("⚠️ Please enter a valid YouTube URL")
    
    # Options
    col1, col2 = st.columns(2)
    with col1:
        max_messages = st.number_input(
            "Max Messages (0 = unlimited)",
            min_value=0, 
            max_value=100000, 
            value=0,
            help="Set 0 for unlimited or limit to test with smaller samples"
        )
    with col2:
        output_format = st.selectbox(
            "Output Format",
            ["JSONL (raw)", "CSV (processed)", "Both"]
        )
    
    # Cookies file upload (for authenticated session)
    st.markdown("---")
    st.subheader("🔐 Session Cookies (Optional)")
    st.markdown("Upload cookies.txt file to avoid bot detection. Export from your browser:")
    st.markdown("- Chrome: DevTools → Network → YouTube → Headers → Cookies")
    st.markdown("- Or use browser extension: 'Get cookies.txt LOCALLY'")
    
    cookies_file = st.file_uploader(
        "Upload cookies.txt (Netscape format)",
        type=["txt"],
        key="cookies_file_uploader",
        help="Required for some videos that block automated scraping"
    )
    
    cookies_path = None
    if cookies_file:
        # Save uploaded cookies to temp file
        cookies_path = "/tmp/uploaded_cookies.txt"
        with open(cookies_path, "wb") as f:
            f.write(cookies_file.getvalue())
        st.success("✅ Cookies file uploaded")
        st.info("Note: Cookies will be used for authentication to avoid bot detection")
    
    # Scrape button
    if st.button("🚀 Start Scraping", type="primary", use_container_width=True):
        if not youtube_url:
            st.error("❌ Please enter a YouTube URL first")
        elif not check_youtube_url(youtube_url):
            st.error("❌ Invalid YouTube URL")
        else:
            st.info("⏳ Starting scraping process... This may take a few minutes.")
            
            with st.spinner("Connecting to YouTube and fetching chat..."):
                max_msg = None if max_messages == 0 else int(max_messages)
                success, output = run_scraper(youtube_url, max_msg, cookies_path)
                
                if success:
                    st.success("✅ Scraping completed successfully!")
                    
                    # Show summary
                    if "Total messages:" in output:
                        for line in output.split('\n'):
                            if "Total messages:" in line:
                                st.write(line)
                    
                    # Refresh data
                    st.rerun()
                else:
                    st.error("❌ Scraping failed. Check logs for details.")
                    st.code(output[-2000:] if len(output) > 2000 else output)


# ============================================================================
# DATA LOADING FUNCTIONS
# ============================================================================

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


# ============================================================================
# DOWNLOAD SECTION
# ============================================================================

def display_download_section():
    """Display download section in dashboard."""
    st.header("📥 Data Download Center")
    
    if not ALL_EVENTS_CSV.exists() and not TEXT_EVENTS_CSV.exists():
        st.warning("No processed data available. Run the scraper first.")
        return
    
    st.markdown("""
    Download your collected chat data in various formats:
    """)
    
    col1, col2, col3 = st.columns(3)
    
    # Download all events CSV
    with col1:
        if ALL_EVENTS_CSV.exists():
            data = ALL_EVENTS_CSV.read_bytes()
            st.download_button(
                label="📥 All Events (CSV)",
                data=data,
                file_name="chat_all.csv",
                mime="text/csv"
            )
    
    # Download text events CSV
    with col2:
        if TEXT_EVENTS_CSV.exists():
            data = TEXT_EVENTS_CSV.read_bytes()
            st.download_button(
                label="📥 Text Events (CSV)",
                data=data,
                file_name="chat_text.csv",
                mime="text/csv"
            )
    
    # Download raw JSONL
    with col3:
        if RAW_DATA_FILE.exists():
            data = RAW_DATA_FILE.read_bytes()
            st.download_button(
                label="📥 Raw Data (JSONL)",
                data=data,
                file_name="chat_data.jsonl",
                mime="application/json"
            )
    
    # Parquet download
    st.markdown("---")
    st.subheader("📦 Parquet Format (for large datasets)")
    
    col1, col2 = st.columns(2)
    
    # Check if parquet files exist or need conversion
    parquet_all = DATA_DIR / "processed" / "chat_all.parquet"
    parquet_text = DATA_DIR / "processed" / "chat_text.parquet"
    
    with col1:
        if parquet_all.exists():
            data = parquet_all.read_bytes()
            st.download_button(
                label="📥 All Events (Parquet)",
                data=data,
                file_name="chat_all.parquet",
                mime="application/octet-stream"
            )
        elif ALL_EVENTS_CSV.exists():
            if st.button("🔄 Convert to Parquet (All Events)"):
                st.info("Converting... please wait")
                df = pd.read_csv(ALL_EVENTS_CSV)
                buffer = io.BytesIO()
                df.to_parquet(buffer, index=False)
                st.download_button(
                    label="📥 Download Parquet",
                    data=buffer.getvalue(),
                    file_name="chat_all.parquet",
                    mime="application/octet-stream"
                )
        else:
            st.info("No data to convert")
    
    with col2:
        if parquet_text.exists():
            data = parquet_text.read_bytes()
            st.download_button(
                label="📥 Text Events (Parquet)",
                data=data,
                file_name="chat_text.parquet",
                mime="application/octet-stream"
            )
        elif TEXT_EVENTS_CSV.exists():
            if st.button("🔄 Convert to Parquet (Text Events)"):
                st.info("Converting... please wait")
                df = pd.read_csv(TEXT_EVENTS_CSV)
                buffer = io.BytesIO()
                df.to_parquet(buffer, index=False)
                st.download_button(
                    label="📥 Download Parquet",
                    data=buffer.getvalue(),
                    file_name="chat_text.parquet",
                    mime="application/octet-stream"
                )
        else:
            st.info("No data to convert")
    
    # Validation report download
    st.markdown("---")
    st.subheader("📋 Reports")
    
    if VALIDATION_REPORT_FILE.exists():
        data = VALIDATION_REPORT_FILE.read_bytes()
        st.download_button(
            label="📥 Validation Report (JSON)",
            data=data,
            file_name="validation_report.json",
            mime="application/json"
        )


# ============================================================================
# EXISTING VISUALISATION FUNCTIONS (modified)
# ============================================================================

def create_sidebar():
    """Create sidebar with controls."""
    with st.sidebar:
        st.header("📋 Dataset Status")
        
        all_exists = ALL_EVENTS_CSV.exists()
        text_exists = TEXT_EVENTS_CSV.exists()
        raw_exists = RAW_DATA_FILE.exists()
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Raw Data", "✅" if raw_exists else "❌")
            st.metric("All Events", "✅" if all_exists else "❌")
        with col2:
            st.metric("Text Events", "✅" if text_exists else "❌")
        
        if VALIDATION_REPORT_FILE.exists():
            report = load_validation_report()
            summary = report.get('summary', {})
            status = summary.get('overall_status', 'UNKNOWN')
            
            if status == 'PASS':
                st.success(f"Validation: {status}")
            elif status == 'WARNING':
                st.warning(f"Validation: {status}")
            else:
                st.error(f"Validation: {status}")
        
        st.divider()
        st.header("🔧 Analysis Settings")
        
        time_bin = st.selectbox("Time Bin", ["1 min", "5 min", "15 min", "30 min", "1 hour"], index=1)
        top_n_users = st.slider("Top N Users", 5, 50, 10)
        message_length_filter = st.slider("Min Message Length", 0, 100, 5)
        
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
        text_messages = len(df_text[df_text['message'].astype(str).str.len() > 0]) if not df_text.empty else 0
        st.metric("Text Messages", text_messages)
    
    with col3:
        unique_users = df_all['author_name'].nunique() if not df_all.empty and 'author_name' in df_all.columns else 0
        st.metric("Unique Users", unique_users)
    
    with col4:
        duration = (df_all['timestamp'].max() - df_all['timestamp'].min()) / 60000 if not df_all.empty and 'timestamp' in df_all.columns else 0
        st.metric("Duration (min)", f"{duration:.1f}")
    
    with st.expander("📋 Dataset Details"):
        if not df_all.empty:
            st.dataframe(df_all.head(), use_container_width=True)
            st.write("**Columns:**", list(df_all.columns))


def display_message_analysis(df_text, controls):
    """Display message analysis."""
    st.header("💬 Message Analysis")
    
    if df_text.empty:
        st.warning("No text messages available for analysis")
        return
    
    df_filtered = df_text[df_text['message'].astype(str).str.len() >= controls['min_message_length']]
    
    if df_filtered.empty:
        st.warning("No messages meet the length criteria")
        return
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Message Length Distribution")
        df_filtered = df_filtered.copy()
        df_filtered['length'] = df_filtered['message'].astype(str).str.len()
        fig = px.histogram(df_filtered, x='length', nbins=20, title="Message Length Distribution")
        fig.update_layout(xaxis_title="Length (chars)", yaxis_title="Count", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader(f"Top {controls['top_n_users']} Users")
        if 'author_name' in df_filtered.columns:
            top_users = df_filtered['author_name'].value_counts().head(controls['top_n_users'])
            fig = px.bar(x=top_users.values, y=top_users.index, orientation='h',
                          title=f"Top {controls['top_n_users']} Active Users")
            fig.update_layout(xaxis_title="Count", yaxis_title="User", showlegend=False)
            st.plotly_chart(fig, use_container_width=True)


def display_temporal_analysis(df_all, controls):
    """Display temporal analysis."""
    st.header("⏰ Temporal Analysis")
    
    if df_all.empty or 'timestamp' not in df_all.columns:
        st.warning("No data available for temporal analysis")
        return
    
    df_temp = df_all.copy()
    df_temp['datetime'] = pd.to_datetime(df_temp['timestamp'], unit='ms')
    
    bin_map = {"1 min": "1min", "5 min": "5min", "15 min": "15min", "30 min": "30min", "1 hour": "1H"}
    time_bin = bin_map[controls['time_bin']]
    
    df_temp.set_index('datetime', inplace=True)
    message_counts = df_temp.resample(time_bin).size()
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Message Frequency Over Time")
        fig = px.line(x=message_counts.index, y=message_counts.values, title=f"Messages per {controls['time_bin']}")
        fig.update_layout(xaxis_title="Time", yaxis_title="Count", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("Hourly Distribution")
        df_temp['hour'] = df_temp.index.hour
        hourly_counts = df_temp.groupby('hour').size()
        fig = px.bar(x=hourly_counts.index, y=hourly_counts.values, title="Messages by Hour")
        fig.update_layout(xaxis_title="Hour (24h)", yaxis_title="Count", showlegend=False, xaxis={'tickmode': 'linear'})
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
        st.subheader("Event Type Distribution")
        event_counts = df_all['message_type'].value_counts()
        fig = px.pie(values=event_counts.values, names=event_counts.index, title="Event Type Distribution")
        fig.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("Super Chat Analysis")
        if 'amount' in df_all.columns and 'currency' in df_all.columns:
            superchat_df = df_all[df_all['amount'] > 0]
            if not superchat_df.empty:
                st.metric("Total Super Chat", f"${superchat_df['amount'].sum():.2f}")
                st.metric("Avg Amount", f"${superchat_df['amount'].mean():.2f}")
            else:
                st.info("No super chat data available")
        else:
            st.info("Super chat fields not found")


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
    
    status = summary.get('overall_status', 'UNKNOWN')
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if status == 'PASS':
            st.success(f"✅ {status}")
        elif status == 'WARNING':
            st.warning(f"⚠️ {status}")
        else:
            st.error(f"❌ {status}")
    
    with col2:
        st.metric("Errors", summary.get('total_errors', 0))
    
    with col3:
        st.metric("Warnings", summary.get('total_warnings', 0))
    
    with st.expander("🔍 Detailed Validation"):
        for check_name, check_result in checks.items():
            st.subheader(f"Check: {check_name}")
            if isinstance(check_result, dict):
                for key, value in check_result.items():
                    if isinstance(value, (int, float, str, bool)):
                        st.write(f"**{key}**: {value}")


def display_export_data(exports):
    """Display export data."""
    st.header("📊 Export Data Analysis")
    
    if not exports:
        st.info("No export data available")
        return
    
    if 'summary' in exports:
        summary = exports['summary']
        st.subheader("Summary Statistics")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("All Events", summary.get('dataset_sizes', {}).get('all_events', 0))
        with col2:
            st.metric("Text Events", summary.get('dataset_sizes', {}).get('text_events', 0))
        with col3:
            st.metric("Unique Users", summary.get('top_users', {}).get('total_unique_users', 0))


def display_dashboard_info():
    """Display dashboard information."""
    st.header("ℹ️ Dashboard Information")
    
    st.markdown("""
    ### About
    Dashboard untuk analisis, scraping, dan download data chat YouTube Live.
    
    ### Features:
    1. **Scraper** - Input URL dan scrape langsung dari dashboard
    2. **Analysis** - Visualisasi dan analisis data
    3. **Download** - Unduh data dalam CSV/JSONL/Parquet
    
    ### Cara Pakai:
    1. Masukkan URL YouTube di tab "Scraper"
    2. Klik "Start Scraping"
    3. Data otomatis tersimpan di folder `data/`
    4. Gunakan tab lain untuk analisis & download
    """)


def main():
    """Main dashboard function."""
    df_all = load_all_events()
    df_text = load_text_events()
    report = load_validation_report()
    exports = load_exports()
    controls = create_sidebar()
    
    tabs = st.tabs([
        "🔽 Scraper",
        "📊 Overview", 
        "💬 Messages", 
        "⏰ Timeline",
        "🎯 Events", 
        "✅ Validation", 
        "📥 Download",
        "ℹ️ Info"
    ])
    
    with tabs[0]:
        display_scraping_section()
    
    with tabs[1]:
        display_dataset_overview(df_all, df_text, exports)
    
    with tabs[2]:
        display_message_analysis(df_text, controls)
    
    with tabs[3]:
        display_temporal_analysis(df_all, controls)
    
    with tabs[4]:
        display_event_analysis(df_all)
    
    with tabs[5]:
        display_validation_report(report)
    
    with tabs[6]:
        display_download_section()
    
    with tabs[7]:
        display_dashboard_info()
    
    st.divider()
    st.markdown("<div style='text-align: center; color: #666; font-size: 0.9em;'>YouTube Chat Dashboard • Streamlit</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
import PIL.Image

# --- FIX FOR PILLOW 10+ ERROR ---
# This patches the missing ANTIALIAS attribute
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS
# --------------------------------

import streamlit as st
from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip
import zipfile
import os
import tempfile
import shutil

# --- CONFIGURATION ---
SAVED_LOGO_FILENAME = "my_default_logo.png" # The file that stays on your computer
LOGO_POSITION = ('left', 'bottom') 
LOGO_MARGIN = 20  
LOGO_SIZE = (200, 200) 

def calculate_coordinates(video_size, logo_size):
    """Calculates the (x, y) coordinates for the logo based on settings."""
    vid_w, vid_h = video_size
    img_w, img_h = logo_size
    
    x = 0
    y = 0
    
    # Horizontal Position
    if LOGO_POSITION[0] == 'left':
        x = LOGO_MARGIN
    elif LOGO_POSITION[0] == 'right':
        x = vid_w - img_w - LOGO_MARGIN
    elif LOGO_POSITION[0] == 'center':
        x = (vid_w / 2) - (img_w / 2)
    else:
        x = LOGO_POSITION[0]

    # Vertical Position
    if LOGO_POSITION[1] == 'top':
        y = LOGO_MARGIN
    elif LOGO_POSITION[1] == 'bottom':
        y = vid_h - img_h - LOGO_MARGIN
    elif LOGO_POSITION[1] == 'center':
        y = (vid_h / 2) - (img_h / 2)
    else:
        y = LOGO_POSITION[1]
        
    return (x, y)

def process_video(video_path, logo_path, output_path):
    """Adds a logo to a single video."""
    try:
        video = VideoFileClip(video_path)
        
        logo = ImageClip(logo_path)
        logo = logo.resize(width=LOGO_SIZE[0]) 
        
        pos_x, pos_y = calculate_coordinates(video.size, logo.size)
        
        logo = logo.set_position((pos_x, pos_y))
        logo = logo.set_duration(video.duration)

        final = CompositeVideoClip([video, logo])
        
        final.write_videofile(
            output_path, 
            codec="libx264", 
            audio_codec="aac", 
            preset="ultrafast", 
            threads=4,
            verbose=False, 
            logger=None
        )
        
        video.close()
        return True
    except Exception as e:
        st.error(f"Error processing {os.path.basename(video_path)}: {e}")
        return False

def generate_preview(video_file_obj, logo_path_str):
    """Generates a single frame preview using a file path for the logo."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as t_vid:
        # Save uploaded video to temp so MoviePy can read it
        t_vid.write(video_file_obj.getbuffer())
        
        video = VideoFileClip(t_vid.name)
        logo = ImageClip(logo_path_str).resize(width=LOGO_SIZE[0])
        
        pos_x, pos_y = calculate_coordinates(video.size, logo.size)
        logo = logo.set_position((pos_x, pos_y))
        
        final_clip = CompositeVideoClip([video, logo]).set_duration(1)
        
        frame_path = os.path.join(tempfile.gettempdir(), "preview_frame.png")
        final_clip.save_frame(frame_path, t=1.0)
        
        video.close()
        return frame_path

# --- STREAMLIT UI ---
st.set_page_config(page_title="Batch Video Logo Watermarker", layout="wide")
st.title("🎬 Batch Video Logo Adder")

st.markdown("""
<style>
    .stButton>button { width: 100%; border-radius: 5px; height: 3em; background-color: #FF4B4B; color: white; }
    .success-msg { color: #00AA00; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

col1, col2 = st.columns([1, 2])

# Initialize session state for path
active_logo_path = None

with col1:
    st.subheader("1. Logo Settings")
    
    # Toggle between New Upload and Saved File
    logo_source = st.radio("Choose Logo Source:", ["Upload New Logo", "Use Saved Default Logo"], horizontal=True)
    
    if logo_source == "Upload New Logo":
        uploaded_logo = st.file_uploader("Upload Logo (PNG/JPG)", type=['png', 'jpg', 'jpeg'])
        
        if uploaded_logo:
            # We must save the uploaded file to a temp path to use it
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as f:
                f.write(uploaded_logo.getbuffer())
                active_logo_path = f.name
            
            # Option to save this as default
            if st.button("💾 Save this logo as Default"):
                with open(SAVED_LOGO_FILENAME, "wb") as f:
                    f.write(uploaded_logo.getbuffer())
                st.success(f"Logo saved as '{SAVED_LOGO_FILENAME}'! You can use it next time.")
                
    else:
        # Check if saved file exists
        if os.path.exists(SAVED_LOGO_FILENAME):
            st.image(SAVED_LOGO_FILENAME, width=150, caption="Your Saved Default Logo")
            active_logo_path = SAVED_LOGO_FILENAME
            st.success("✅ Loaded saved logo.")
        else:
            st.error("❌ No saved logo found. Please upload a new one and save it first.")

    st.divider()
    st.subheader("2. Upload Videos")
    uploaded_videos = st.file_uploader("Select Videos", type=['mp4', 'mov', 'avi'], accept_multiple_files=True)
    st.info(f"Position: {LOGO_POSITION} | Size: {LOGO_SIZE[0]}px")

with col2:
    st.subheader("3. Preview Alignment")
    if active_logo_path and uploaded_videos:
        if st.button("Generate Preview (1st Video)"):
            with st.spinner("Generating preview frame..."):
                try:
                    # Pass the active_logo_path (string) instead of the file object
                    preview_img = generate_preview(uploaded_videos[0], active_logo_path)
                    st.image(preview_img, caption="Preview Result", use_column_width=True)
                except Exception as e:
                    st.error(f"Preview failed: {e}")
    else:
        st.write("Ensure a logo is selected (uploaded or saved) and videos are added.")

st.divider()

if st.button("🚀 PROCESS ALL VIDEOS"):
    if not uploaded_videos or not active_logo_path:
        st.error("Please ensure both a logo and video files are ready.")
    else:
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        with tempfile.TemporaryDirectory() as temp_dir:
            zip_path = os.path.join(temp_dir, "processed_videos.zip")
            processed_files = []
            
            total_videos = len(uploaded_videos)
            
            for i, vid_file in enumerate(uploaded_videos):
                status_text.text(f"Processing video {i+1}/{total_videos}: {vid_file.name}")
                
                # Save input video to temp
                temp_input_path = os.path.join(temp_dir, f"input_{vid_file.name}")
                with open(temp_input_path, "wb") as f:
                    f.write(vid_file.getbuffer())
                
                output_filename = f"branded_{vid_file.name}"
                temp_output_path = os.path.join(temp_dir, output_filename)
                
                # Process using the active logo path (whether temp or saved)
                success = process_video(temp_input_path, active_logo_path, temp_output_path)
                
                if success:
                    processed_files.append(temp_output_path)
                
                progress_bar.progress((i + 1) / total_videos)

            if processed_files:
                status_text.text("Zipping files...")
                with zipfile.ZipFile(zip_path, 'w') as zipf:
                    for file in processed_files:
                        zipf.write(file, os.path.basename(file))
                
                with open(zip_path, "rb") as f:
                    st.success("✅ All videos processed successfully!")
                    st.download_button(
                        label="📥 Download All Videos (ZIP)",
                        data=f,
                        file_name="branded_videos.zip",
                        mime="application/zip"
                    )
            else:
                st.error("No videos were processed successfully.")
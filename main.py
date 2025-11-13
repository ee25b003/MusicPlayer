import curses  # For terminal UI
import os      # For file and folder operations
import vlc     # VLC python bindings for audio playback
import time    # Sleep and timing
import yt_dlp  # YouTube downloader to get audio streams
from urllib.parse import quote  # For URL encoding search queries
import re      # Regular expressions
import requests  # For HTTP requests
import random   # Shuffling playlists
import threading  # Preloading next songs asynchronously

# Add VLC DLL directory if needed (Windows-specific)
os.add_dll_directory(r"C:\Program Files\VideoLAN\VLC")


# Utility function: Format seconds into mm:ss
def fmt_time(seconds):
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m:02}:{s:02}"


# Function to print a scrollable menu
def print_menu(stdscr, selected_row_idx, items, start_index=0):
    stdscr.clear()
    curses.curs_set(0)  # Hide cursor
    stdscr.keypad(True)

    # Initialize color pair for highlighting selected row
    curses.start_color()
    curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_WHITE)

    height, width = stdscr.getmaxyx()
    max_visible = height - 1  # Max visible items in terminal

    # Slice list to only show visible items
    visible_items = items[start_index:start_index + max_visible]

    # Display each item in menu
    for i, item in enumerate(visible_items):
        display_text = item[:width - 1]  # Trim text to terminal width
        if (start_index + i) == selected_row_idx:
            stdscr.attron(curses.color_pair(1))  # Highlight selected
            stdscr.addstr(i, 0, display_text)
            stdscr.attroff(curses.color_pair(1))
        else:
            stdscr.addstr(i, 0, display_text)

    stdscr.refresh()


# Home menu: main navigation
def home(stdscr):
    items = ["Folder", "Playlist", "Web Search", "Exit"]
    current_row = 0

    print_menu(stdscr, current_row, items)
    stdscr.nodelay(False)  # Wait for key input (blocking)

    while True:
        key = stdscr.getch()

        # Navigate menu
        if key == curses.KEY_UP:
            current_row = (current_row - 1) % len(items)
        elif key == curses.KEY_DOWN:
            current_row = (current_row + 1) % len(items)
        elif key in [curses.KEY_ENTER, 10, 13]:  # Enter key
            selected_home = items[current_row]
            return selected_home

        print_menu(stdscr, current_row, items)


# Folder menu: show local songs
def folder(stdscr):
    folder_songs = os.listdir("songs")  # List files in "songs" folder
    audio_exts = [".mp3", ".wav", ".ogg", ".flac"]
    items = [f for f in folder_songs if os.path.splitext(f)[1].lower() in audio_exts]
    items.append("Back")  # Option to go back to home
    current_row = 0
    start_index = 0

    height, width = stdscr.getmaxyx()
    max_visible = height - 1

    print_menu(stdscr, current_row, items, start_index)
    stdscr.nodelay(False)  # Menu waits for key input

    while True:
        key = stdscr.getch()

        # Navigate menu with scrolling
        if key == curses.KEY_UP:
            current_row = (current_row - 1) % len(items)
            if current_row < start_index:
                start_index = max(0, current_row)
            elif current_row == len(items) - 1:
                start_index = max(0, len(items) - max_visible)
        if key == curses.KEY_DOWN:
            current_row = (current_row + 1) % len(items)
            if current_row >= start_index + max_visible:
                start_index = min(current_row - max_visible + 1, len(items) - max_visible)
            elif current_row == 0:
                start_index = 0
        elif key in [curses.KEY_ENTER, 10, 13]:
            if items[current_row] == "Back":
                return  # Go back to home menu
            else:
                song_player(stdscr, "folder", items[current_row])  # Play selected song
        print_menu(stdscr, current_row, items)


# Preload next few songs in playlist asynchronously
def preload_next_songs(preload_cache, songs, start_index, preload_count=3):
    def _preload():
        for i in range(1, preload_count + 1):
            next_index = (start_index + i) % len(songs)
            if next_index not in preload_cache:
                query = songs[next_index]
                try:
                    audio_url, duration, title = get_audio_url(query)
                    preload_cache[next_index] = (audio_url, duration, title)
                except Exception:
                    preload_cache[next_index] = (None, None, None)

    threading.Thread(target=_preload, daemon=True).start()


# Playlist menu
def playlist(stdscr):
    items = ["Start Playlist", "Start Playlist (Shuffled)", "View Playlist", "Add to Playlist", "Back"]
    current_row = 0

    print_menu(stdscr, current_row, items)
    stdscr.nodelay(False)

    while True:
        key = stdscr.getch()

        # Navigate playlist menu
        if key == curses.KEY_UP:
            current_row = (current_row - 1) % len(items)
        if key == curses.KEY_DOWN:
            current_row = (current_row + 1) % len(items)
        elif key in [curses.KEY_ENTER, 10, 13]:
            selected = items[current_row]
            if selected == "Back":
                return
            elif selected == "View Playlist":
                view_playlist(stdscr)
            elif selected == "Add to Playlist":
                add_to_playlist(stdscr)
            elif selected == "Start Playlist":
                start_playlist(stdscr)
            elif selected == "Start Playlist (Shuffled)":
                start_playlist_shuffled(stdscr)
        print_menu(stdscr, current_row, items)


# Add a song to playlist.txt
def add_to_playlist(stdscr):
    playlist_file = "playlist.txt"
    stdscr.nodelay(False)
    curses.curs_set(1)
    stdscr.clear()
    stdscr.addstr(0, 0, "Type song name (press ESC to return): ")
    stdscr.refresh()

    input_str = ""
    while True:
        key = stdscr.get_wch()

        if key in ("\n", "\r"):
            break
        elif key in (curses.KEY_BACKSPACE, "\b", "\x7f"):
            input_str = input_str[:-1]
            stdscr.move(0, len("Type song name (press ESC to return): ") + len(input_str))
            stdscr.clrtoeol()
        elif key == "\x1b":  # Escape key
            return
        elif isinstance(key, str) and key.isprintable():
            input_str += key
        
        stdscr.addstr(0, len("Type song name (press ESC to return): "), input_str)
        stdscr.refresh()
    
    curses.curs_set(0)
    stdscr.clear()
    stdscr.refresh()
    query = input_str.strip()

    if not query:
        return
    
    if not os.path.exists(playlist_file):
        with open(playlist_file, "w") as f:
            pass

    # Prevent duplicates
    with open(playlist_file, "r") as f:
        existing_songs = [line.strip().lower() for line in f if line.strip()]

    if query.lower() in existing_songs:
        stdscr.addstr(0, 0, f'"{query}" is already in the playlist')
        stdscr.refresh()
        time.sleep(2)
        return
    
    with open(playlist_file, "a+") as f:
        f.seek(0, os.SEEK_END)
        if f.tell() > 0:
            f.seek(f.tell() - 1)
            last_char = f.read(1)
            if last_char != "\n":
                f.write("\n")
        f.write(query + "\n")

    stdscr.addstr(0, 0, f'Added "{query}" to playlist')
    stdscr.refresh()
    time.sleep(1.5)


# Start playlist sequentially
def start_playlist(stdscr):
    playlist_file = "playlist.txt"
    if not os.path.exists(playlist_file):
        stdscr.addstr(0, 0, "Playlist file not found.")
        stdscr.refresh()
        time.sleep(2)
        return

    with open(playlist_file, "r") as f:
        songs = [line.strip() for line in f if line.strip()]

    if not songs:
        stdscr.addstr(0, 0, "Playlist is empty.")
        stdscr.refresh()
        time.sleep(2)
        return

    preload_cache = {}
    index = 0
    while True:
        query = songs[index]
        stdscr.clear()
        stdscr.addstr(0, 0, f"Searching YouTube for: {query}")
        stdscr.refresh()

        # Use preloaded audio if available
        if index in preload_cache:
            audio_url, duration, title = preload_cache.pop(index)
        else:
            audio_url, duration, title = get_audio_url(query)

        if not audio_url:
            stdscr.addstr(2, 0, f"No results for '{query}', skipping...")
            stdscr.refresh()
            time.sleep(2)
            index = (index + 1) % len(songs)
            continue

        preload_next_songs(preload_cache, songs, index)

        result = song_player(stdscr, "web", {"url": audio_url, "title": title, "duration": duration}, is_playlist=True)
        
        # Handle user controls
        if result == "quit":
            return
        elif result == "next":
            index = (index + 1) % len(songs)
        elif result == "prev":
            index = (index - 1) % len(songs)
        else:
            index = (index + 1) % len(songs)


# Start playlist with shuffled order
def start_playlist_shuffled(stdscr):
    playlist_file = "playlist.txt"
    if not os.path.exists(playlist_file):
        stdscr.addstr(0, 0, "Playlist file not found.")
        stdscr.refresh()
        time.sleep(2)
        return

    with open(playlist_file, "r") as f:
        songs = [line.strip() for line in f if line.strip()]

    if not songs:
        stdscr.addstr(0, 0, "Playlist is empty.")
        stdscr.refresh()
        time.sleep(2)
        return

    preload_cache = {}

    while True:
        random.shuffle(songs)
        for i, query in enumerate(songs):
            stdscr.clear()
            stdscr.addstr(0, 0, f"Searching YouTube for: {query}")
            stdscr.refresh()

            if i in preload_cache:
                audio_url, duration, title = preload_cache.pop(i)
            else:
                audio_url, duration, title = get_audio_url(query)

            if not audio_url:
                stdscr.addstr(2, 0, f"No results for '{query}', skipping...")
                stdscr.refresh()
                time.sleep(2)
                continue

            preload_next_songs(preload_cache, songs, i)

            result = song_player(stdscr, "web", {"url": audio_url, "title": title, "duration": duration}, is_playlist=True)

            if result == "quit":
                return
            elif result == "next":
                continue
            elif result == "prev":
                prev_index = (i - 1) % len(songs)
                prev_query = songs[prev_index]
                if prev_index in preload_cache:
                    audio_url, duration, title = preload_cache.pop(prev_index)
                else:
                    audio_url, duration, title = get_audio_url(prev_query)
                song_player(stdscr, "web", {"url": audio_url, "title": title, "duration": duration}, is_playlist=True)


# Get YouTube audio URL without downloading
def get_audio_url(query):
    url = f"https://www.youtube.com/results?search_query={quote(query)}%20Song%20Lyrics"
    headers = {"User-Agent": "Mozilla/5.0"}
    html = requests.get(url, headers=headers).text
    video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
    if not video_ids:
        return None, None, None

    youtube_url = f"https://www.youtube.com/watch?v={video_ids[0]}"
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'skip_download': True
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=False)
        audio_url = info['url']
        duration = info.get('duration', 0)
        title = info.get('title', query)
    
    return audio_url, duration, title


# Web search: search YouTube and play song
def web_search(stdscr):
    while True:
        curses.curs_set(1)
        stdscr.clear()
        stdscr.addstr(0, 0, "Type song name (press ESC to return): ")
        stdscr.refresh()

        input_str = ""
        while True:
            key = stdscr.get_wch()

            if key in ("\n", "\r"):
                break
            elif key in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                input_str = input_str[:-1]
                stdscr.move(0, len("Type song name (press ESC to return): ") + len(input_str))
                stdscr.clrtoeol()
            elif key == "\x1b":
                return
            elif isinstance(key, str) and key.isprintable():
                input_str += key
            
            stdscr.addstr(0, len("Type song name (press ESC to return): "), input_str)
            stdscr.refresh()
        
        curses.curs_set(0)
        stdscr.clear()
        stdscr.refresh()
        query = input_str.strip()

        if not query:
            return
        
        stdscr.addstr(0, 0, f"Searching YouTube for: {query}")
        stdscr.refresh()

        try:
            audio_url, duration, title = get_audio_url(query)
            if not audio_url:
                stdscr.addstr(2, 0, "No results found.")
                stdscr.refresh()
                time.sleep(2)
                continue

        except Exception as e:
            stdscr.addstr(3, 0, f"Error: {e}")
            stdscr.addstr(4, 0, "Press any key to return...")
            stdscr.refresh()
            stdscr.getch()
            continue

        stdscr.clear()
        stdscr.addstr(0, 0, f"Found: {title}")
        stdscr.addstr(2, 0, "Loading audio stream...")
        stdscr.refresh()
        time.sleep(1)

        song_player(stdscr, "web", {"url": audio_url, "title": title, "duration": duration})

        stdscr.nodelay(False)


# View playlist contents
def view_playlist(stdscr):
    playlist_file = "playlist.txt"
    with open(playlist_file, "r") as f:
        items = [line.strip() for line in f if line.strip()]
    items.append("Back")
    current_row = 0
    start_index = 0

    height, width = stdscr.getmaxyx()
    max_visible = height - 1

    print_menu(stdscr, current_row, items, start_index)
    stdscr.nodelay(False)

    while True:
        key = stdscr.getch()

        if key == curses.KEY_UP:
            current_row = (current_row - 1) % len(items)
            if current_row < start_index:
                start_index = max(0, current_row)
            elif current_row == len(items) - 1:
                start_index = max(0, len(items) - max_visible)
        if key == curses.KEY_DOWN:
            current_row = (current_row + 1) % len(items)
            if current_row >= start_index + max_visible:
                start_index = min(current_row - max_visible + 1, len(items) - max_visible)
            elif current_row == 0:
                start_index = 0
        elif key in [curses.KEY_ENTER, 10, 13]:
            if items[current_row] == "Back":
                return
        print_menu(stdscr, current_row, items, start_index)


# Main song player: handles both local and web songs
def song_player(stdscr, play_type, song_info, is_playlist=False):
    vlc_instance = vlc.Instance()
    bar_width = 40
    curses.curs_set(0)
    stdscr.nodelay(True)  # Non-blocking input during playback
    stdscr.clear()

    if play_type == "folder":
        source = os.path.join("songs", song_info)
        song_name = song_info
        song_length = None
    elif play_type == "web":
        source = song_info["url"]
        song_name = song_info["title"]
        song_length = song_info.get("duration", 0)

    player = vlc_instance.media_player_new()
    media = vlc_instance.media_new(source)
    player.set_media(media)
    player.play()
    time.sleep(0.3)  # Give VLC a moment to start

    if play_type != "web":
        song_length_ms = player.get_media().get_duration()
        song_length = song_length_ms / 1000 if song_length_ms > 0 else 0

    paused = False
    running = True
    status_text = "Playing"
    control_hint = "Controls: [P]ause  [R]estart  [Q]uit"
    if is_playlist:
        control_hint += "  [N]ext  [B]ack"

    while running:
        try:
            key = stdscr.getkey()
            key = key.lower()
            if key == "p":
                if paused:
                    player.play()
                    paused = False
                    status_text = "Playing"
                else:
                    player.pause()
                    paused = True
                    status_text = "Paused"
            elif key == "r":
                player.stop()
                player.play()
                paused = False
                status_text = "Playing"
            elif key == "q":
                player.stop()
                stdscr.nodelay(False)
                return "quit"
            elif is_playlist and key == "n":
                player.stop()
                stdscr.nodelay(False)
                return "next"
            elif is_playlist and key == "b":
                player.stop()
                stdscr.nodelay(False)
                return "prev"
        except:
            pass  # No key pressed

        # Update progress bar
        elapsed = player.get_time() / 1000
        progress = min(elapsed / song_length, 1.0) if song_length > 0 else 0
        pos = int(progress * bar_width)
        bar = "[" + "=" * pos + ">" + " " * (bar_width - pos - 1) + "]"
        time_str = (
            f"{fmt_time(elapsed)} / {fmt_time(song_length)}"
            if song_length > 0
            else f"{fmt_time(elapsed)} / ??"
        )

        # Display song info
        stdscr.erase()
        stdscr.addstr(0, 0, f"Now Playing: {song_name}")
        stdscr.addstr(2, 0, f"{bar} {time_str}")
        stdscr.addstr(4, 0, f"{status_text}")
        stdscr.addstr(6, 0, control_hint)
        stdscr.refresh()

        if player.get_state() == vlc.State.Ended:
            stdscr.nodelay(False)
            return "next"
        time.sleep(0.1)


# Main program loop
def main(stdscr):
    while True:
        selected = home(stdscr)
        if selected == "Folder":
            folder(stdscr)
        elif selected == "Playlist":
            playlist(stdscr)
        elif selected == "Web Search":
            web_search(stdscr)
        elif selected == "Exit":
            break


# Start curses application
curses.wrapper(main)

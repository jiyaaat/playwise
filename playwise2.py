import os
import pygame
import tkinter as tk
from tkinter import filedialog, messagebox, font, simpledialog
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from collections import deque, defaultdict
import time
import heapq

class Song:
    def __init__(self, title, artist, genre, duration, path):
        self.title = title
        self.artist = artist
        self.genre = genre
        self.duration = duration
        self.path = path
        self.rating = 0
        self.play_count = 0

    def __str__(self):
        return f"{self.title} - {self.artist}"

class Node:
    def __init__(self, song):
        self.song = song
        self.prev = None
        self.next = None

class Playlist:
    def __init__(self):
        self.head = None
        self.tail = None

    def add_song(self, song):
        node = Node(song)
        if not self.head:
            self.head = self.tail = node
        else:
            self.tail.next = node
            node.prev = self.tail
            self.tail = node

    def delete_song(self, song_to_delete):
        current = self.head
        while current:
            if current.song == song_to_delete:
                if current.prev:
                    current.prev.next = current.next
                else:
                    self.head = current.next
                if current.next:
                    current.next.prev = current.prev
                else:
                    self.tail = current.prev
                return True
            current = current.next
        return False

    def move_song(self, from_idx, to_idx):
        if from_idx == to_idx:
            return
        songs = self.to_list()
        song = songs.pop(from_idx)
        songs.insert(to_idx, song)
        self.clear()
        for s in songs:
            self.add_song(s)

    def reverse(self):
        current = self.head
        temp = None
        while current:
            temp = current.prev
            current.prev = current.next
            current.next = temp
            current = current.prev
        if temp:
            self.head = temp.prev

    def to_list(self):
        current, res = self.head, []
        while current:
            res.append(current.song)
            current = current.next
        return res

    def clear(self):
        self.head = self.tail = None

class PlaybackHistory:
    def __init__(self):
        self.stack = deque()

    def push(self, song):
        self.stack.append(song)

    def undo(self):
        if len(self.stack) > 1:
            self.stack.pop()
            return self.stack.pop()
        return None

class RatingBSTNode:
    def __init__(self, rating):
        self.rating = rating
        self.songs = []
        self.left = self.right = None

class RatingBST:
    def __init__(self):
        self.root = None

    def insert(self, song):
        self.root = self._insert(self.root, song)

    def _insert(self, node, song):
        if not node:
            node = RatingBSTNode(song.rating)
        if song.rating == node.rating:
            node.songs.append(song)
        elif song.rating < node.rating:
            node.left = self._insert(node.left, song)
        else:
            node.right = self._insert(node.right, song)
        return node

    def search(self, rating):
        node = self.root
        while node:
            if rating == node.rating:
                return node.songs
            node = node.left if rating < node.rating else node.right
        return []

class MusicApp:
    BACKGROUND_COLOR = "#121212"
    UI_COLOR = "#282828"
    TEXT_COLOR = "#FFFFFF"
    MUTED_TEXT_COLOR = "#B3B3B3"
    ACCENT_COLOR = "#1DB954"

    def __init__(self, root):
        self.root = root
        self.root.title("PlayWise")
        self.root.geometry("1200x800")
        self.root.configure(bg=self.BACKGROUND_COLOR)

        pygame.mixer.init()

        self.playlist = Playlist()
        self.history = PlaybackHistory()
        self.bst = RatingBST()
        self.song_map = {}
        self.current_song = None
        self.is_paused = False
        self.is_playing = False

        self.setup_styles()
        self.create_widgets()
        self.update_progress()

    def setup_styles(self):
        self.style = tb.Style()
        
        self.default_font = font.nametofont("TkDefaultFont")
        self.default_font.configure(family="Segoe UI", size=10)
        self.heading_font = font.Font(family="Segoe UI", size=11, weight="bold")

        self.style.configure("Custom.Treeview", background=self.BACKGROUND_COLOR,
                             fieldbackground=self.BACKGROUND_COLOR, foreground=self.TEXT_COLOR,
                             rowheight=30, borderwidth=0)
        self.style.configure("Custom.Treeview.Heading", background=self.BACKGROUND_COLOR,
                             foreground=self.MUTED_TEXT_COLOR, font=self.heading_font, borderwidth=0)
        self.style.map("Custom.Treeview.Heading", relief=[('active', 'flat')])
        self.style.map("Custom.Treeview", background=[('selected', self.ACCENT_COLOR)])

        self.style.configure("Control.TButton", font=("Segoe UI Symbol", 14), padding=5,
                             background=self.BACKGROUND_COLOR, foreground=self.MUTED_TEXT_COLOR,
                             borderwidth=0, relief="flat")
        self.style.map("Control.TButton",
                       foreground=[('pressed', self.TEXT_COLOR), ('active', self.TEXT_COLOR)],
                       background=[('pressed', self.BACKGROUND_COLOR), ('active', self.BACKGROUND_COLOR)])

        self.style.configure("Sidebar.TButton", font=("Segoe UI", 10, "bold"),
                             background=self.UI_COLOR, foreground=self.MUTED_TEXT_COLOR,
                             borderwidth=0, anchor="w", padding=(15, 8))
        self.style.map("Sidebar.TButton",
                       foreground=[('pressed', self.TEXT_COLOR), ('active', self.TEXT_COLOR)],
                       background=[('pressed', self.UI_COLOR), ('active', '#333333')])
 
        self.style.configure("Custom.Horizontal.TScale", troughcolor='#535353', background=self.ACCENT_COLOR,
                             foreground=self.ACCENT_COLOR, lightcolor=self.ACCENT_COLOR, darkcolor=self.ACCENT_COLOR,
                             bordercolor=self.ACCENT_COLOR, relief='flat')
        self.style.map('Custom.Horizontal.TScale',
                       background=[('active', self.TEXT_COLOR)])

    def create_widgets(self):
        self.left_sidebar = tb.Frame(self.root, width=240, style="dark")
        self.main_content = tb.Frame(self.root, style="dark")
        self.player_bar = tb.Frame(self.root, height=90, style="dark")

        self.left_sidebar.pack(side=LEFT, fill=Y)
        self.player_bar.pack(side=BOTTOM, fill=X)
        self.main_content.pack(side=RIGHT, fill=BOTH, expand=True)

        self.left_sidebar.pack_propagate(False)
        
        self.create_left_sidebar()
        self.create_main_content()
        self.create_player_bar()

    def create_left_sidebar(self):
        sidebar_frame = tb.Frame(self.left_sidebar, style="dark")
        sidebar_frame.pack(pady=20, padx=5, fill=X)

        logo_label = tb.Label(sidebar_frame, text="🎵 PlayWise", font=("Segoe UI", 16, "bold"), style="inverse-dark")
        logo_label.pack(pady=10, padx=15, anchor="w")

        btns = [
            ("➕ Add Song", self.add_song),
            ("🗑️ Delete Song", self.delete_selected),
            ("🔄 Reverse Playlist", self.reverse_playlist),
            ("📊 Dashboard", self.dashboard_snapshot)
        ]
        for text, cmd in btns:
            tb.Button(sidebar_frame, text=text, command=cmd, style="Sidebar.TButton").pack(fill=X, pady=2)
        
        tb.Separator(sidebar_frame, style="dark").pack(fill=X, pady=10)

        sort_btns = [
            ("Sort by Title", self.sort_by_title),
            ("Sort by Duration", self.sort_by_duration),
            ("Genre Balance Check", self.genre_check),
            ("📈 Cache Top Songs", self.prompt_for_cache_count)
        ]
        for text, cmd in sort_btns:
            tb.Button(sidebar_frame, text=text, command=cmd, style="Sidebar.TButton").pack(fill=X, pady=2)
            
    def create_main_content(self):
        self.song_tree = tb.Treeview(self.main_content, columns=("Title", "Artist", "Genre", "Duration"),
                                      show="headings", style="Custom.Treeview")
        
        self.song_tree.heading("Title", text="TITLE")
        self.song_tree.heading("Artist", text="ARTIST")
        self.song_tree.heading("Genre", text="GENRE")
        self.song_tree.heading("Duration", text="DURATION")

        self.song_tree.column("Title", width=300)
        self.song_tree.column("Artist", width=200)
        self.song_tree.column("Genre", width=150)
        self.song_tree.column("Duration", width=100, anchor="center")

        vsb = tb.Scrollbar(self.main_content, orient="vertical", command=self.song_tree.yview)
        self.song_tree.configure(yscrollcommand=vsb.set)
        
        vsb.pack(side=RIGHT, fill=Y)
        self.song_tree.pack(fill=BOTH, expand=True, padx=(20,0), pady=20)
        
        self.song_tree.bind("<Double-1>", self.play_selected_from_event)

    def create_player_bar(self):
        player_frame = tb.Frame(self.player_bar, style="dark")
        player_frame.pack(pady=5, padx=20, fill=BOTH, expand=True)

        self.now_playing_label = tb.Label(player_frame, text="Nothing playing", font=("Segoe UI", 10), style="inverse-dark")
        self.now_playing_label.pack(side=LEFT, anchor="w")

        controls_frame = tb.Frame(player_frame, style="dark")
        controls_frame.pack(side=TOP, fill=X, expand=True)

        btn_frame = tb.Frame(controls_frame, style="dark")
        btn_frame.pack()
        
        self.undo_btn = tb.Button(btn_frame, text="⏮", command=self.undo_play, style="Control.TButton")
        self.play_pause_btn = tb.Button(btn_frame, text="▶", command=self.toggle_play_pause, style="Control.TButton")
        self.next_btn = tb.Button(btn_frame, text="⏭", command=self.play_next, style="Control.TButton")
        
        self.undo_btn.pack(side=LEFT, padx=10)
        self.play_pause_btn.pack(side=LEFT, padx=10)
        self.next_btn.pack(side=LEFT, padx=10)

        progress_container = tb.Frame(controls_frame, style="dark")
        progress_container.pack(fill=X, expand=True, padx=150)

        self.time_elapsed_label = tb.Label(progress_container, text="0:00", style="secondary-inverse")
        self.progress_bar = tb.Scale(progress_container, from_=0, to=100, style="Custom.Horizontal.TScale", command=self.set_song_position)
        self.time_total_label = tb.Label(progress_container, text="0:00", style="secondary-inverse")
        
        self.time_elapsed_label.pack(side=LEFT)
        self.progress_bar.pack(side=LEFT, fill=X, expand=True, padx=10)
        self.time_total_label.pack(side=LEFT)

        volume_frame = tb.Frame(player_frame, style="dark")
        volume_frame.pack(side=RIGHT, anchor="e")
        volume_label = tb.Label(volume_frame, text="🔊", font=("Segoe UI Symbol", 12), style="inverse-dark")
        self.volume_slider = tb.Scale(volume_frame, from_=0, to=1, command=self.set_volume, style="Custom.Horizontal.TScale")
        self.volume_slider.set(0.5)
        pygame.mixer.music.set_volume(0.5)

        volume_label.pack(side=LEFT, padx=5)
        self.volume_slider.pack(side=LEFT)

    def update_playlist_view(self):
        for i in self.song_tree.get_children():
            self.song_tree.delete(i)
        
        self.song_map.clear()
        songs = self.playlist.to_list()
        for song in songs:
            duration_str = time.strftime('%M:%S', time.gmtime(int(song.duration)))
            item_id = self.song_tree.insert("", "end", values=(song.title, song.artist, song.genre, duration_str))
            self.song_map[item_id] = song
    
    def add_song(self):
        file = filedialog.askopenfilename(title="Select an MP3 file", filetypes=[("MP3 files", "*.mp3")])
        if file:
            try:
                audio = pygame.mixer.Sound(file)
                duration_sec = int(audio.get_length())
                filename = os.path.basename(file)
                title = os.path.splitext(filename)[0]

                parts = title.split(' - ')
                artist = parts[0].strip() if len(parts) > 1 else "Unknown Artist"
                title_clean = parts[1].strip() if len(parts) > 1 else title
                
                song = Song(title_clean, artist, "Pop", str(duration_sec), file)
                self.playlist.add_song(song)
                self.bst.insert(song)
                self.update_playlist_view()
                messagebox.showinfo("Success", f"Added: {title_clean}")
            except Exception as e:
                messagebox.showerror("Error", f"Could not load file: {e}")

    def play_song(self, song):
        if song:
            pygame.mixer.music.load(song.path)
            pygame.mixer.music.play()
            self.current_song = song
            self.is_playing = True
            self.is_paused = False
            self.history.push(song)
            song.play_count += 1
            self.now_playing_label.config(text=f"{song.title} - {song.artist}")
            self.play_pause_btn.config(text="⏸")
            self.progress_bar.config(to=int(song.duration))
            total_duration_str = time.strftime('%M:%S', time.gmtime(int(song.duration)))
            self.time_total_label.config(text=total_duration_str)

    def play_selected_from_event(self, event):
        selected_item = self.song_tree.focus()
        if selected_item:
            song = self.song_map.get(selected_item)
            self.play_song(song)

    def play_next(self):
        if not self.current_song: return
        
        all_items = self.song_tree.get_children()
        current_iid = None
        for iid, song in self.song_map.items():
            if song == self.current_song:
                current_iid = iid
                break

        if current_iid:
            next_index = self.song_tree.index(current_iid) + 1
            if next_index < len(all_items):
                next_iid = all_items[next_index]
                next_song = self.song_map.get(next_iid)
                self.song_tree.selection_set(next_iid)
                self.song_tree.focus(next_iid)
                self.play_song(next_song)

    def toggle_play_pause(self):
        if not self.current_song:
            first_item = self.song_tree.get_children()
            if first_item:
                song = self.song_map.get(first_item[0])
                self.play_song(song)
            return

        if self.is_paused:
            pygame.mixer.music.unpause()
            self.is_paused = False
            self.is_playing = True
            self.play_pause_btn.config(text="⏸")
        else:
            pygame.mixer.music.pause()
            self.is_paused = True
            self.is_playing = False
            self.play_pause_btn.config(text="▶")

    def undo_play(self):
        song = self.history.undo()
        if song:
            self.play_song(song)
        else:
            messagebox.showinfo("Undo", "No previous song in history for this session.")

    def delete_selected(self):
        selected_item = self.song_tree.focus()
        if selected_item:
            song = self.song_map.get(selected_item)
            if song and messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{song.title}'?"):
                if song == self.current_song:
                    pygame.mixer.music.stop()
                    self.current_song = None
                    self.now_playing_label.config(text="Nothing playing")
                
                self.playlist.delete_song(song)
                self.update_playlist_view()

    def reverse_playlist(self):
        self.playlist.reverse()
        self.update_playlist_view()
        messagebox.showinfo("Playlist", "Playlist has been reversed.")
        
    def sort_by_title(self):
        songs = sorted(self.playlist.to_list(), key=lambda s: s.title.lower())
        self.playlist.clear()
        for song in songs:
            self.playlist.add_song(song)
        self.update_playlist_view()

    def sort_by_duration(self):
        songs = sorted(self.playlist.to_list(), key=lambda s: int(s.duration))
        self.playlist.clear()
        for song in songs:
            self.playlist.add_song(song)
        self.update_playlist_view()

    def genre_check(self):
        genres = defaultdict(int)
        songs = self.playlist.to_list()
        if not songs:
            messagebox.showinfo("Genre Check", "Playlist is empty.")
            return

        for s in songs:
            genres[s.genre] += 1
        total = len(songs)
        
        overloaded_genres = [g for g, c in genres.items() if (c / total) > 0.7]
        if overloaded_genres:
            messagebox.showwarning("Genre Overload", f"More than 70% of songs are of genre(s): {', '.join(overloaded_genres)}")
        else:
            messagebox.showinfo("Genre Check", "Genres seem balanced. No single genre dominates more than 70%.")

    def dashboard_snapshot(self):
        songs = self.playlist.to_list()
        if not songs:
            messagebox.showinfo("Snapshot", "No songs in playlist to generate a dashboard.")
            return

        longest = sorted(songs, key=lambda s: int(s.duration), reverse=True)[:5]
        recent = list(reversed(self.history.stack))[:5]
        top_rated = sorted(songs, key=lambda s: s.rating, reverse=True)[:5]

        snap = "--- Top 5 Longest Songs ---\n"
        snap += "\n".join([f"{s.title} - {time.strftime('%M:%S', time.gmtime(int(s.duration)))}" for s in longest]) or "N/A"
        snap += "\n\n--- Recently Played ---\n"
        snap += "\n".join([s.title for s in recent]) or "N/A"
        snap += "\n\n--- Top Rated Songs (Feature Placeholder) ---\n"
        snap += "\n".join([f"{s.title} - {s.rating}★" for s in top_rated]) or "N/A"
        
        messagebox.showinfo("Dashboard Snapshot", snap)

    def prompt_for_cache_count(self):
        n = simpledialog.askinteger("Cache Top Songs",
                                    "How many top songs would you like to cache for offline use?",
                                    parent=self.root, minvalue=1, initialvalue=5)
        
        if n is not None:
            self.cache_top_songs(n)

    def cache_top_songs(self, n):
        songs = self.playlist.to_list()
        if not songs:
            messagebox.showinfo("Cache", "Playlist is empty. Nothing to cache.")
            return

        top_songs = heapq.nlargest(n, songs, key=lambda s: s.play_count)

        if not top_songs or top_songs[0].play_count == 0:
            messagebox.showinfo("Cache", "No songs have been played yet. Play some songs to build a ranking!")
            return

        message = f"--- Top {len(top_songs)} Most Played Songs Cached ---\n\n"
        message += "These songs would now be simulated as available offline.\n\n"
        message += "\n".join([f"'{s.title}' (Played {s.play_count} times)" for s in top_songs])

        messagebox.showinfo("Offline Playlist Cached", message)

    def set_volume(self, val):
        pygame.mixer.music.set_volume(float(val))

    def set_song_position(self, val):
        if self.current_song:
            if self.is_playing or self.is_paused:
                pos_sec = int(float(val))
                was_paused = self.is_paused
                pygame.mixer.music.play(start=pos_sec)
                if was_paused:
                    pygame.mixer.music.pause()
            
    def update_progress(self):
        if self.is_playing and not self.is_paused and pygame.mixer.music.get_busy():
            current_pos_sec = self.progress_bar.get() + 1
            
            self.progress_bar.set(current_pos_sec)
            elapsed_str = time.strftime('%M:%S', time.gmtime(current_pos_sec))
            self.time_elapsed_label.config(text=elapsed_str)

        elif self.is_playing and not pygame.mixer.music.get_busy():
            self.play_next()
        
        self.root.after(1000, self.update_progress)

if __name__ == "__main__":
    root = tb.Window(themename="darkly")
    app = MusicApp(root)
    root.mainloop()
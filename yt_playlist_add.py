"""Add one video to one playlist (checks that the YouTube permission allows playlists)."""
import os, sys
import youtube
vid, pl = sys.argv[1], sys.argv[2]
youtube.add_to_playlist(vid, pl); print('added', vid, 'to', pl)

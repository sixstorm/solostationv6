import sqlite3
import os
import random
import time
import mpv
from datetime import datetime, timedelta
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn

# Rich Console
console = Console()

# Load local env variables
load_dotenv()

database = os.getenv("CATALOG_DB")

# MPV
player = mpv.MPV(
    sub="no",
    vo="gpu",
    gpu_context="drm",
    hwdec="drm-copy",
    input_default_bindings=True,
    input_vo_keyboard=True,
    input_terminal=True,
    terminal="yes",
    mute="yes"
)

class Media:
    """ Parent class for all media types """
    def __init__(self, name, runtime, count, filepath):
        self.name = name
        self.runtime = runtime
        self.count = count
        self.filepath = filepath
        self.start = None
        self.end = None

    def __str__(self):
        return f'\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\n'

    def __repr__(self):
        return f'Filepath: {self.filepath} - Start: {self.start} - End: {self.end}'


def unpack_comm(comm):
    """ Unpacks tuple and returns Media class object"""
    id, tags, runtime, count, filepath = comm
    return Media("commercial", runtime, count, filepath)

def unpack_episode(episode):
    """ Unpacks tuple and returns Media class object"""
    id, name, showname, season, episode, overview, tvdb_id, tags, runtime, chapters, count, lastplayed, filepath = episode
    return Media(name, runtime, count, filepath)

def unpack_movie(movie):
    """ Unpacks tuple and returns Media class object"""
    id, name, overview, tvdb_id, tags, runtime, chapters, count, lastplayed, filepath = movie
    return Media(name, runtime, count, filepath)

def get_episodes():
    """ Returns 30 of the lowest playback count episodes from the DB """

    # Read in all TV episodes, sorted by Count, shuffle results
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()

        # Get lowest count number
        cursor.execute('SELECT Count FROM TV ORDER BY Count')
        count = cursor.fetchone()[0]
        # console.print(f'Lowest Count: {count}')

        # Get all episodes with this count
        cursor.execute(f'SELECT * FROM TV WHERE Count = {count}')
        lc_episodes = cursor.fetchall()
        # console.print(f'Found: {len(lc_episodes)}; Count: {count}')

        # Increase count until 30 episodes are found
        while len(lc_episodes) <= 30:
            count += 1
            console.print(f'Not enough episodes gathered, counting up to {count}')
            cursor.execute(f'SELECT * FROM TV WHERE Count = {count}')
            lc_episodes.extend(cursor.fetchall())
            # console.print(len(lc_episodes))

        random.shuffle(lc_episodes)
    conn.close()
    return lc_episodes

def get_movies():
    """ Returns 20 of the lowest playback count episodes from the DB """

    # Read in all movies, sorted by Count, shuffle results
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()

        # Get lowest count number
        cursor.execute('SELECT Count FROM MOVIES ORDER BY Count')
        count = cursor.fetchone()[0]

        # Get all movies with this count
        cursor.execute(f'SELECT * FROM MOVIES WHERE Count = {count}')
        lc_movies = cursor.fetchall()

        while len(lc_movies) < 20:
            count += 1
            console.print(f'Not enough movies gathered, counting up to {count}')
            cursor.execute(f'SELECT * FROM MOVIES WHERE Count = {count}')
            lc_movies.extend(cursor.fetchall())

        random.shuffle(lc_movies)
    conn.close()
    return lc_movies

def get_commercial(comm_number):
    """ Returns 1 commercial of the lowest playback count from the DB """

    # Get a single commercial based on lowest Count
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()

        # Get lowest count number
        cursor.execute('SELECT Count FROM COMMERCIALS ORDER BY Count')
        count = cursor.fetchone()[0]

        # Get all commercials with this count
        cursor.execute(f'SELECT * FROM COMMERCIALS WHERE Count = {count}')
        lc_comms = cursor.fetchall()
        # console.print(f'Grabbed [bold green]{len(lc_comms)}[/bold green] commercials for {count} count')

        random.shuffle(lc_comms)
    conn.close()
    return lc_comms[:comm_number]

def update_last_played(media):
    """ Updates LastPlayed column in Database when item is selected """
    if 'tv' in media.filepath:
        table = 'TV'
    elif 'movies' in media.filepath:
        table = 'MOVIES'
    else:
        raise ValueError(f'Media {media.filepath} does not have proper table flag')
        return

    now_stamp = datetime.strftime(datetime.now(), '%Y-%m-%d %H:%M:%S')

    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()

        cursor.execute(f'UPDATE {table} SET LastPlayed = "{now_stamp}" WHERE Filepath = "{media.filepath}"')
        conn.commit()
    conn.close()
    

def build_block(marker):
    """ Build a single block of programming """
    episodes = get_episodes()
    movies = get_movies()

    media_list = []
    block_time = 0
    played_first = random.choices(['comm','media'], weights=[50, 50])
    comm_number = random.randint(3,5)
    media_choice = random.choices(['episode', 'movie'], weights=[50, 20])

    # console.print(f'Playing {played_first}, {media_choice}')
    chosen_commercials = get_commercial(comm_number)
    media = episodes[0] if media_choice[0] == 'episode' else movies[0]
    
    match played_first[0]:
        case 'comm':
            for c in chosen_commercials:
                temp_media = unpack_comm(c)
                temp_media.start = marker
                temp_media.end = marker + timedelta(seconds=float(temp_media.runtime))
                media_list.append(temp_media)

            if 'tv' in media:
                temp_media = unpack_episode(media)
            else:
                temp_media = unpack_movie(media)
            temp_media.start = marker
            temp_media.end = marker + timedelta(seconds=float(temp_media.runtime))
            update_last_played(temp_media)
            media_list.append(temp_media)
        case 'media':
            if 'tv' in media:
                temp_media = unpack_episode(media)
            else:
                temp_media = unpack_movie(media)
            temp_media.start = marker
            temp_media.end = marker + timedelta(seconds=float(temp_media.runtime))
            update_last_played(temp_media)
            media_list.append(temp_media)

            for c in chosen_commercials:
                temp_media = unpack_comm(c)
                temp_media.start = marker
                temp_media.end = marker + timedelta(seconds=float(temp_media.runtime))
                media_list.append(temp_media)

    for item in media_list:
        block_time += float(item.runtime)
    block_time = round(block_time, 2)
    # console.print(f'Block Time: {block_time}')

    return media_list


if __name__ == "__main__":
    """ Builds programming blocks and appends to MPV's playlist for playback """
    today = datetime.now()
    start_time = today.replace(hour=0,minute=0,second=0,microsecond=0)
    cut_time = today.replace(hour=23,minute=0,second=0,microsecond=0)
    marker = start_time
    total_time = (cut_time - marker).seconds
    final_schedule = []

    with Progress() as p:
        task = p.add_task('Building schedule...', total=total_time)

        while marker < cut_time:
            for item in build_block(marker):
                final_schedule.append(item)
                marker += timedelta(seconds=float(item.runtime))
            p.update(
                task,
                completed = (marker - start_time).seconds
            )
        p.update(
            task,
            completed = (marker - start_time).seconds
        )

    now = datetime.now()
    playing_now = [item for item in final_schedule if item.start <= now and item.end > now][0]
    console.print(f'{playing_now=}')

    # Where do we advance to?
    skip_time = now - playing_now.start

    # Add all items to the MPV playlist
    for item in final_schedule:
        # print(item)
        player.playlist_append(item.filepath)

    # What playlist position is this file?
    console.print(f'Playlist pos should be {final_schedule.index(playing_now)}')
    for index, item in enumerate(player.playlist):
        if item.get('filename') == playing_now.filepath:
            console.print(f'MPV says PN should be playlist position {index}')
            # Go to playlist pos
            player.playlist_pos = index
            break

    # Start playback and then seek
    skip_time_seconds = int(skip_time.total_seconds())
    player.wait_until_playing()
    player.command('seek', skip_time_seconds, 'absolute+exact')

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        console.print('MPV Shutting Down...')
        player.terminate()



    # # Set playlist position to 0 and start playback
    # player.playlist_pos = 0
    # while True:
    #     player.wait_for_playback()


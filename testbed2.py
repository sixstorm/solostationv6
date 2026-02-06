import sqlite3
import os
import random
import time
import mpv
from datetime import datetime, timedelta
from statistics import mean
from math import log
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
    def __init__(self, name: str, tags: str, runtime: str, count: int, last_played: int, filepath: str) -> None:
        self.name = name
        self.tags = tags
        self.runtime = runtime
        self.count = count
        self.last_played = last_played
        self.filepath = filepath
        self.start = None
        self.end = None

    def __str__(self):
        return f'\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\n'

    def __repr__(self):
        return f'Filepath: {self.filepath} - Start: {self.start} - End: {self.end}'

class Episode(Media):
    """ Episode Class """
    def __init__(self, name: str, show_name: str, season: int, episode: int, overview: str, tvdb_id: str, tags: str, runtime: str, chapters: int, count: int, last_played: str, filepath: str):
        super().__init__(name, tags, runtime, count, last_played, filepath)
        self.show_name = show_name
        self.season = season
        self.episode = episode
        self.overview = overview
        self.tvdb_id = tvdb_id
        self.chapters = chapters
        self.score = 0

    def calc_score(self, total_episodes) -> None:
        if self.last_played is None:
            age = 24
        else:
            age = (datetime.now() - datetime.strptime(self.last_played, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600

        self.score = age - total_episodes * 4

        # if self.last_played == None:
        #     recency_bonus = 0
        #     hours_since_last_played = 0
        # else:
        #     hours_since_last_played = (datetime.now() - datetime.strptime(self.last_played, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600
        #     recency_bonus = min(hours_since_last_played / 24, 7)
        # self.score = (total_episodes * 1.0) - (recency_bonus * 0.8)

    def __str__(self) -> str:
        return f'\nEPISODE:\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\nScore: {self.score}\n'

    def __repr__(self) -> str:
        return f'\nEPISODE:\nFilepath: {self.filepath} - LP: {self.last_played} - Start: {self.start} - End: {self.end}'

class Movie(Media):
    """ Movie Class """
    def __init__(self, name: str, overview: str, tvdb_id: str, tags: str, runtime: str, chapters: int, count: int, last_played: str, filepath: str):
        super().__init__(name, tags, runtime, count, last_played, filepath)
        self.overview = overview
        self.tvdb_id = tvdb_id
        self.chapters = chapters

    def __str__(self) -> str:
        return f'\nMOVIE:\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\n'

    def __repr__(self) -> str:
        return f'\nMOVIE:\nFilepath: {self.filepath} - Start: {self.start} - End: {self.end}'

class Commercial(Media):
    """ Commercial Class """
    def __init__(self, tags: str, runtime: str, count: int, last_played: str, filepath: str):
        super().__init__('commercial', tags, runtime, count, last_played, filepath)

    def __str__(self) -> str:
        return f'\nCOMM:\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\n'

    def __repr__(self) -> str:
        return f'\nCOMM:\nFilepath: {self.filepath} - Start: {self.start} - End: {self.end}'

def unpack_comm(comm) -> Commercial:
    """ Unpacks tuple and returns Media class object"""
    id, tags, runtime, count, last_played, filepath = comm
    return Commercial(tags, runtime, count, last_played, filepath)

def unpack_episode(episode) -> Episode:
    """ Unpacks tuple and returns Media class object"""
    id, name, showname, season, episode, overview, tvdb_id, tags, runtime, chapters, count, last_played, filepath = episode
    return Episode(name, showname, season, episode, overview, tvdb_id, tags, runtime, chapters, count, last_played, filepath)

def unpack_movie(movie) -> Movie:
    """ Unpacks tuple and returns Media class object"""
    id, name, overview, tvdb_id, tags, runtime, chapters, count, last_played, filepath = movie
    return Movie(name, overview, tvdb_id, tags, runtime, chapters, count, last_played, filepath)

def get_episodes():
    """ Returns all episodes from the DB """

    # Read in all TV episodes, sorted by Count, shuffle results
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM TV ORDER BY Count')
        episodes_from_db = cursor.fetchall()
    conn.close()

    episodes = [unpack_episode(e) for e in episodes_from_db]
    return episodes

def get_movies():
    """ Returns all movies from the DB """

    # Read in all movies, sorted by Count, shuffle results
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM MOVIES ORDER BY Count')
        movies_from_db = cursor.fetchall()
    conn.close()

    movies = [unpack_movie(m) for m in movies_from_db]
    return movies

def get_commercials():
    """ Returns all commercials from the DB """

    # Get a single commercial based on lowest Count
    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM COMMERCIALS ORDER BY Count')
        comms_from_db = cursor.fetchall()
    conn.close()

    comms = [unpack_comm(c) for c in comms_from_db]
    return comms

def update_last_played(media):
    """ Updates LastPlayed and Count column in Database when item is selected """
    if isinstance(media, Episode):
        table = 'TV'
    if isinstance(media, Movie):
        table = 'MOVIES'
    if isinstance(media, Commercial):
        table = 'COMMERCIALS'

    now_stamp = datetime.strftime(datetime.now(), '%Y-%m-%d %H:%M:%S')

    with sqlite3.connect(database) as conn:
        cursor = conn.cursor()
        cursor.execute(f'UPDATE {table} SET LastPlayed = "{now_stamp}" WHERE Filepath = "{media.filepath}"')
        cursor.execute(f'UPDATE {table} SET Count = Count + 1 WHERE Filepath = "{media.filepath}"')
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
                update_last_played(temp_media)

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
                update_last_played(temp_media)

    for item in media_list:
        block_time += float(item.runtime)
    block_time = round(block_time, 2)

    return media_list

# def score_show(episodes):
#     last_played_times = [
#         datetime.strptime(ep.last_played, '%Y-%m-%d %H:%M:%S') for ep in episodes if ep.last_played
#     ]

#     if not last_played_times:
#         return 100

#     hours = (datetime.now() - max(last_played_times)).total_seconds() / 3600
#     return hours - len(episodes) * 2

def score_series():
    episodes = get_episodes()

    series_names = set([s.show_name for s in episodes])
    series_metadata = []
    for series in series_names:
        series_episodes_lp = [ep for ep in episodes if ep.show_name == series and ep.last_played]
        series_metadata.append({
            'name': series,
            'count': len(series_episodes_lp),
            'total_episodes': len([ep for ep in episodes if ep.show_name == series]),
            'lpe': sorted(series_episodes_lp, key=lambda e: e.last_played)[0]
        })

    # console.print(series_metadata)

    # Score
    now = datetime.now()
    for series in series_metadata:
        lpe_hours = (datetime.strptime(series['lpe'].last_played, '%Y-%m-%d %H:%M:%S') - now).total_seconds()
        console.print(f'{lpe_hours=}')
        series['recency_score'] = 48 / (lpe_hours + 1)
        avg_count = mean(ep.count for ep in episodes if ep.show_name == series['name'])
        series['exposure_score'] = log(avg_count + 1) * 2
        series['size_score'] = log(series['total_episodes'] + 1)
        series['total_score'] = series['recency_score'] + series['exposure_score'] + series['size_score']
    
    console.print(series_metadata)

    selected_series = min(series_metadata, key=lambda x:x['total_score'])
    console.print(f'I should select series {selected_series["name"]}')


if __name__ == "__main__":

    score_series()
    exit()

    # Get all episodes
    episodes = get_episodes()

    # Gather episode count per series and generate score
    series_names = set([s.show_name for s in episodes])
    series_metadata = []
    for series in series_names:
        series_metadata.append({
            "name": series,
            "count": len([e for e in episodes if e.show_name == series]),
            "score": score_show([e for e in episodes if e.show_name == series])
        })
    console.print(series_metadata)

    # Choose series based on series score
    chosen_series = min(series_metadata, key=lambda e: e["score"])
    console.print(f'I should choose an episode from {chosen_series["name"]}')

    # Calculate score for each episode belonging to chosen series
    for episode in [e for e in episodes if e.show_name == chosen_series['name']]:
        total_episode_count = len([e for e in episodes if e.show_name == episode.show_name])
        episode.calc_score(total_episode_count)

    # Choose episodes bsed on episode scores for chosen series
    episode = max([epi for epi in episodes if epi.score], key=lambda e: e.score)

    # Update Last Player and Count attributes
    update_last_played(episode)
    console.print(episode)
    
#############

    # movies = get_movies()
    # console.print(movies[0])
    # commercials = get_commercials()
    # console.print(commercials[0])



    # """ Builds programming blocks and appends to MPV's playlist for playback """
    # today = datetime.now()
    # start_time = today.replace(hour=0,minute=0,second=0,microsecond=0)
    # cut_time = today.replace(hour=23,minute=0,second=0,microsecond=0)
    # marker = start_time
    # total_time = (cut_time - marker).seconds
    # final_schedule = []

    # with Progress() as p:
    #     task = p.add_task('Building schedule...', total=total_time)

    #     while marker < cut_time:
    #         for item in build_block(marker):
    #             final_schedule.append(item)
    #             marker += timedelta(seconds=float(item.runtime))
    #         p.update(
    #             task,
    #             completed = (marker - start_time).seconds
    #         )
    #     p.update(
    #         task,
    #         completed = (marker - start_time).seconds
    #     )

    # now = datetime.now()
    # playing_now = [item for item in final_schedule if item.start <= now and item.end > now][0]
    # console.print(f'{playing_now=}')

    # # Where do we advance to?
    # skip_time = now - playing_now.start

    # # Add all items to the MPV playlist
    # for item in final_schedule:
    #     player.playlist_append(item.filepath)

    # # What playlist position is this file?
    # console.print(f'Playlist pos should be {final_schedule.index(playing_now)}')
    # for index, item in enumerate(player.playlist):
    #     if item.get('filename') == playing_now.filepath:
    #         console.print(f'MPV says PN should be playlist position {index}')
    #         # Go to playlist pos
    #         player.playlist_pos = index
    #         break

    # # Start playback and then seek
    # skip_time_seconds = int(skip_time.total_seconds())
    # player.wait_until_playing()
    # player.command('seek', skip_time_seconds, 'absolute+exact')

    # try:
    #     while True:
    #         time.sleep(1)
    # except KeyboardInterrupt:
    #     console.print('MPV Shutting Down...')
    #     player.terminate()
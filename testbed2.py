import sqlite3
import os
import random
import math
import time
import mpv
from datetime import datetime, timedelta
from statistics import mean
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn
from rich.table import Table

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
        self.age = 0 

    def __str__(self) -> str:
        return f'\nEPISODE:\nName: {self.name}\nRuntime: {self.runtime}\nCount: {self.count}\nFilepath: {self.filepath}\nStart: {self.start}\nEnd: {self.end}\nLP: {self.last_played}\nAge: {self.age}\n'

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

class MediaRepo:
    def __init__(self, db_path=database):
        self.conn = sqlite3.connect(db_path)

    def _get_cursor(self):
        return self.conn.cursor()

    def get_episodes(self):
        cur = self._get_cursor()
        cur.execute('SELECT * FROM TV ORDER BY Count')
        return [unpack_episode(epi) for epi in cur.fetchall()]

    def get_movies(self):
        cur = self._get_cursor()
        cur.execute('SELECT * FROM MOVIES ORDER BY Count')
        return [unpack_movie(movie) for movie in cur.fetchall()]

    def get_commercials(self):
        cur = self._get_cursor()
        cur.execute('SELECT * FROM COMMERCIALS ORDER BY Count')
        return [unpack_comm(comm) for comm in cur.fetchall()]

    def update_media_count(self, media):
        if isinstance(media, Episode):
            table = 'TV'

        now_stamp = datetime.strftime(datetime.now(), '%Y-%m-%d %H:%M:%S')

        cur = self._get_cursor()
        cur.execute(f'UPDATE {table} SET LastPlayed = "{now_stamp}" WHERE Filepath = "{media.filepath}"')
        cur.execute(f'UPDATE {table} SET Count = Count + 1 WHERE Filepath = "{media.filepath}"')
        self.conn.commit()

        cur.execute(f'SELECT ShowName,Count,LastPlayed FROM TV WHERE Filepath = "{media.filepath}"')
        console.print(cur.fetchall())


# def get_episodes():
#     """ Returns all episodes from the DB """

#     # Read in all TV episodes, sorted by Count, shuffle results
#     with sqlite3.connect(database) as conn:
#         cursor = conn.cursor()
#         cursor.execute('SELECT * FROM TV ORDER BY Count')
#         episodes_from_db = cursor.fetchall()
#     conn.close()

#     episodes = [unpack_episode(e) for e in episodes_from_db]
#     return episodes

# def get_movies():
#     """ Returns all movies from the DB """

#     # Read in all movies, sorted by Count, shuffle results
#     with sqlite3.connect(database) as conn:
#         cursor = conn.cursor()
#         cursor.execute('SELECT * FROM MOVIES ORDER BY Count')
#         movies_from_db = cursor.fetchall()
#     conn.close()

#     movies = [unpack_movie(m) for m in movies_from_db]
#     return movies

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
    
    # console.print(series_metadata)

    selected_series = min(series_metadata, key=lambda x:x['total_score'])
    return selected_series['name']

def organize_series():
    episodes = get_episodes()
    series_metadata = []
    show_names = list(set([epi.show_name for epi in episodes]))
    for show_name in show_names:
        series_metadata.append(
            {
                'name': show_name,
                'total_episodes': len([epi for epi in episodes if epi.show_name == show_name]),
            }
        )

def hours_since(last_played: str) -> float:
    if last_played is None:
        # return float('inf')
        return 0
    return (datetime.now() - datetime.strptime(
        last_played, '%Y-%m-%d %H:%M:%S'
    )).total_seconds() / 3600

def collect_series_data(episodes: list) -> list:
    # Collect series data
    all_series_names = list(set([epi.show_name for epi in episodes]))
    all_series_data = []
    for series in all_series_names:
        # Determine latest played episode
        all_episodes = [epi for epi in episodes if epi.show_name == series and epi.last_played is not None]
        if all_episodes:
            lpe_episode = min(all_episodes, key=lambda e: e.last_played)
            hours= hours_since(lpe_episode.last_played)
            # console.print(f'Show {series} - {hours}')
        else:
            hours = 0

        all_series_data.append({
            'name': series,
            'unplayed_count': len([epi for epi in episodes if epi.show_name == series and epi.last_played is None]),
            'played_count': len([epi for epi in episodes if epi.show_name == series and epi.last_played is not None]),
            'latest_played': hours
        })

    return all_series_data

def select_series(all_series_data: list):
    # Choose a series
    UNPLAYED_FACTOR = 0.5
    AGE_FACTOR = 1.0
    series_weights = {
        'Seinfeld': 1.0,
        'Scrubs': 1.0,
        'The Simpsons': 0.5,
        'The Fresh Prince of Bel Air': 1.5,
        'Friends': 1.5,
        'The Golden Girls': 2
    }
    weights = []
    series_list = []

    for s in all_series_data:
        unplayed_weight = math.log1p(s['unplayed_count']) * UNPLAYED_FACTOR
        age_weight = (s['latest_played'] / 24) * AGE_FACTOR
        weight = (unplayed_weight + age_weight) * series_weights[s['name']]
        weights.append(weight)
        series_list.append(s)

    console.print(weights)
    return random.choices(series_list, weights=weights, k=1)[0]

def select_episode(all_episodes: list) -> Episode:
    UNPLAYED_WEIGHT = 20
    AGE_FACTOR = 1.0
    episode_weights = []

    for epi in all_episodes:
        weight = (UNPLAYED_WEIGHT if epi.last_played else UNPLAYED_WEIGHT * 10) + (AGE_FACTOR * hours_since(epi.last_played))
        episode_weights.append(weight)
    
    return random.choices(all_episodes, weights=episode_weights, k=1)[0]
        

if __name__ == "__main__":
    # Create media repository
    repo = MediaRepo()

    # Create marker
    today = datetime.now()
    start_time = today.replace(hour=0,minute=0,second=0,microsecond=0)
    cut_time = today.replace(hour=12,minute=0,second=0,microsecond=0)
    marker = start_time
    total_time = (cut_time - marker).seconds
    final_schedule = []

    while marker < cut_time:
        # Get all episodes and select a series
        episodes = repo.get_episodes()
        all_series_data = collect_series_data(episodes)
        series_chosen = select_series(all_series_data)
        console.print(series_chosen)

        # Choose an episode from the chosen series
        all_episodes = [epi for epi in episodes if epi.show_name == series_chosen['name']]
        episode_chosen = select_episode(all_episodes)
        final_schedule.append(episode_chosen)

        # Update database
        repo.update_media_count(episode_chosen)
        
        # Update marker
        marker += timedelta(seconds=float(episode_chosen.runtime))

    table = Table(title='Schedule')
    table.add_column('Show')
    table.add_column('Season')
    table.add_column('Episode')
    table.add_column('Count')
    for epi in final_schedule:
        table.add_row(epi.show_name, str(epi.season), str(epi.episode), str(epi.count))
    console.print(table)




    # series_last_played = {}

    # Organizing episodes
    # organize_series()

    # Calculate hours since last played, store in Age attribute
    # for epi in episodes:
    #     series = epi.show_name
    #     if epi.last_played:
    #         epi.age = hours_since(epi.last_played)
    #     if epi.age < 72:
    #         stale.append(epi)
    #     elif epi.age < 24:
    #         okay.append(epi)
    #     else:
    #         fresh.append(epi)

    #     series_last_played[epi.show_name] = min(series_last_played.get(epi.show_name, float('inf')), epi.age)
    # console.print(f'Stale: {len(stale)}')
    # console.print(f'Okay: {len(okay)}')
    # console.print(f'Fresh: {len(fresh)}')
    
    # chosen_series = random.choice(series_names)
    # console.print(f'Series {chosen_series} chosen')

    # chosen_episode = random.choice([epi for epi in episodes if epi.show_name == chosen_series])
    # update_last_played(chosen_episode)


    # For each "block", do a dice roll
    # Values will decide 1 episode per series, back to back, or mini-marathon


    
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
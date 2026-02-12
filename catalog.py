import sqlite3
import tvdb_v4_official
import re
import os
from dotenv import load_dotenv
import glob
import json
import ffmpeg
from rich.console import Console
from rich.progress import Progress, SpinnerColumn
import time

load_dotenv()

# Global Vars
tv_root = os.getenv("TV_ROOT")
movie_root = os.getenv("MOVIE_ROOT")
comm_root = os.getenv("COMM_ROOT")
web_root = os.getenv("WEB_ROOT")
database = os.getenv("CATALOG_DB")
console = Console()

class MediaRepo:
    def __init__(self, db_path=database):
        self.conn = sqlite3.connect(db_path)

    def _get_cursor(self):
        return self.conn.cursor()

    def _initialize_tables(self):
        # TV
        tv_query = """
            CREATE TABLE IF NOT EXISTS TV(
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Name TEXT,
                ShowName TEXT,
                Season INTEGER,
                Episode INTEGER,
                Overview TEXT,
                TVDB_ID TEXT,
                Tags TEXT,
                Runtime TEXT,
                Chapters INTEGER,
                Count INTEGER,
                LastPlayed TEXT,
                Filepath TEXT
            );
        """

        # Commercials
        comm_query = """
            CREATE TABLE IF NOT EXISTS COMMERCIALS(
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Tags TEXT,
                Runtime TEXT,
                Count INTEGER,
                LastPlayed TEXT,
                Filepath TEXT
            );
        """

        # Web
        web_query = """
            CREATE TABLE IF NOT EXISTS WEB(
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Tags TEXT,
                Runtime TEXT,
                Count INTEGER,
                Filepath TEXT
            );
        """

        # Movies
        movies_query = """
            CREATE TABLE IF NOT EXISTS MOVIES(
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Name TEXT,
                Overview TEXT,
                TVDB_ID TEXT,
                Tags TEXT,
                Runtime TEXT,
                Chapters INTEGER,
                Count INTEGER,
                LastPlayed TEXT,
                Filepath TEXT
            );
        """

        all_queries = [tv_query, movies_query, web_query, comm_query]
        for query in all_queries:
            cur = self._get_cursor
            cur.execute(query)

    def insert_record(self, table: str, query: str) -> None:
        cur = self._get_cursor()
        cur.execute(query)

    def check_in_repo(self, table: str, file: str) -> bool:
        cur = self._get_cursor()
        cur.execute(f'SELECT * FROM {table} WHERE Filepath="{file}"')
        if cur.fetchone():
            return True
        else:
            return False

    def _get_runtime(self, file: str) -> str:
        try:
            probe = ffmpeg.probe(file)
            duration = str(round(float(probe["format"]["duration"]), 2))
            return duration
        except ffmpeg.Error as e:
            print(f"FFMPEG Error: {e.stderr.decode('utf8')}", file=sys.stderr)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)

    def _get_chapters(self, file: str) -> int:
        console.print(f'Chapters for {file}')
        try:
            probe = ffmpeg.probe(
                file,
                cmd="ffprobe",
                show_chapters=None,
                print_format="json"
            )
            chapters = len(probe["chapters"])
            return chapters
        except ffmpeg.Error as e:
            print(f"FFMPEG Error: {e.stderr.decode('utf8')}", file=sys.stderr)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)

    def _update_tv(self):
        for show_root_folder in next(os.walk(tv_root))[1]:
            console.print(f'Updating {show_root_folder}')
            # Parsing and fetching metadata
            show_name = re.search(".+?(?=\s\()", show_root_folder)[0]
            show_year = re.search("\(([0-9]{4})\)", show_root_folder)[1]
            series_full_json_file = f"{tv_root}/{show_root_folder}/series-extended.json"
            episode_json_file = f"{tv_root}/{show_root_folder}/episodes.json"

            # Check to see if Series JSON file is missing or empty
            if not os.path.exists(series_full_json_file) or os.path.getsize(series_full_json_file) == 0:
                console.print(f'Missing Series JSON file for {show_root_folder}')

                try:
                    console.print(f'Searching for {show_name} on TVDB API')
                    results = tvdb.search(query=show_name, type='series', year=show_year)  # Returns list of dicts
                    series_exact_match = results[0]

                    # Export series metadata
                    try:
                        with open(series_full_json_file, 'w') as file:
                            json.dump(series_exact_match, file, indent=4)
                    except Exception as e:
                        console.print(f'Series JSON Export Failure: {e}')
                except Exception as e:
                    console.print(f'TVDB Search Exception Error: {e}')
                except IndexError as e:
                    console.print(results)
                    console.print(f'TVDB Search Index Error: {e}')

            # Load Series JSON
            with open(series_full_json_file, 'r') as file:
                series_metadata = json.load(file)

            # Check to see if Episode JSON file is missing or empty
            if not os.path.exists(episode_json_file) or os.path.getsize(episode_json_file) == 0:
                console.print(f'Missing Episode JSON file for {show_root_folder}')
                
                try:
                    console.print('Searching for episode metadata on TVDB')
                    page = 0
                    all_episodes = []
                    
                    while True:
                        episode_data = tvdb.get_series_episodes(series_metadata["tvdb_id"], page=page)
                        episodes = episode_data.get("episodes", [])
                        if not episodes:
                            break

                        all_episodes.extend(episodes)
                        page += 1

                    # Export episode metadata
                    try:
                        with open(episode_json_file, 'w') as file:
                            json.dump(all_episodes, file, indent=4)
                    except Exception as e:
                        console.print(f'Series JSON Export Failure: {e}')

                except Exception as e:
                    console.print(f'TVDB Search Exception Error: {e}')
                except IndexError as e:
                    console.print(results)
                    console.print(f'TVDB Search Index Error: {e}')

            # Load Episode JSON
            with open(episode_json_file, 'r') as file:
                episode_metadata = json.load(file)
            if not episode_metadata:
                break
            
            console.print(show_root_folder)
            console.print(f'Series JSON: {series_full_json_file}\nEpisode JSON: {episode_json_file}\n')

            # Walk through all episodes and add to database
            all_episode_files = glob.glob(f'{tv_root}/{show_root_folder}/*/*.mp4', recursive=True) + glob.glob(f'{tv_root}/{show_root_folder}/*/*.mkv', recursive=True)
            for episode in all_episode_files:
                if not self.check_in_repo('TV', episode):
                    console.print(f'Episode {episode} is not in the database')

                    # Parse season and episode number
                    season_number = (re.search('S(\d{2})', episode).group(1)).lstrip('0')
                    episode_number = (re.search('E(\d{2})', episode).group(1)).lstrip('0')

                    # console.print(f'Checking for {season_number}:{episode_number}')

                    # Find episode data in episode metadata
                    try:
                        episode_data = [
                            epi
                            for epi in episode_metadata
                            if epi['seasonNumber'] == int(season_number)
                            and epi['number'] == int(episode_number)
                        ][0]
                    except Exception as e:
                        console.print(f'Episode data error: {e}')
                        break

                    tags = ['tv']
                    tags = str(','.join(tags))

                    if episode_metadata:
                        # Insert into database
                        query = f"""
                        INSERT INTO TV (
                            Name, 
                            ShowName, 
                            Season, 
                            Episode, 
                            Overview, 
                            TVDB_ID, 
                            Tags, 
                            Runtime, 
                            Chapters, 
                            Count,
                            LastPlayed,
                            Filepath
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """
                        insert_data = (episode_data["name"], show_name, season_number, episode_number, episode_data["overview"], episode_data["id"], tags, self._get_runtime(episode), self._get_chapters(episode), 0, None, episode)
                        console.print(insert_data)
                        try:
                            self._get_cursor().execute(query, insert_data)
                        except Exception as e:
                            print(f"Episode insert error: {e}")
        self.conn.commit()




def connect_tvdb():
    api_key = os.getenv("TVDB_API_KEY")
    return tvdb_v4_official.TVDB(api_key)

tvdb = connect_tvdb()
repo = MediaRepo()
repo._update_tv()
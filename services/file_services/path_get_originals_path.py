import os
import posixpath
import sys
from configuration.settings import Settings


def _path_key(path):
    """Nøgle til sammenligning: uden afsluttende '/', og case-insensitiv på Windows."""
    path = path.rstrip('/')
    return path.lower() if sys.platform == 'win32' else path



def _is_same_or_under(path_key, location_key):
    """True hvis path_key er lig med location_key eller ligger under den (match på hele mappenavne)."""
    return path_key == location_key or path_key.startswith(location_key + '/')

def isOriginalsPath(path):
    """
    Returnerer True, hvis path er lig med eller ligger under en konfigureret originals_location
    ('originals_locations' i Settings), ellers False.

    Forudsætter '/' som skilletegn i alle stier.
    """
    if not path:
        return False

    path = path.replace('\\', '/')

    # Er path en fil, bruges dens mappe
    if os.path.isfile(path):
        path = posixpath.dirname(path)

    path_key = _path_key(path)

    for pair in (Settings.get('originals_locations') or []):
        originals_location = pair.get('originals_location')
        if not originals_location:
            continue
        if _is_same_or_under(path_key, _path_key(originals_location)):
            return True

    return False




def getPhotosPath(originals_path):
    """
    Finder den foto-mappe, der svarer til originals_path, ud fra Settings 'originals_locations'.

    Forudsætter '/' som skilletegn i alle stier.
    Returnerer altid en mappesti (et evt. filnavn i originals_path fjernes).
    Returnerer None, hvis originals_path ikke ligger under nogen konfigureret originals-location
    """
    if not originals_path:
        return None

    originals_path = originals_path.replace('\\', '/')

    # Er originals_path en fil, bruges dens mappe
    if os.path.isfile(originals_path):
        originals_path = posixpath.dirname(originals_path)

    originals_key = _path_key(originals_path)
    originals_stripped = originals_path.rstrip('/')

    pairs = [p for p in (Settings.get('originals_locations') or [])
             if p.get('photo_location') and p.get('originals_location')]

    best_pair = None
    best_key_length = -1

    for pair in pairs:
        location_key = _path_key(pair['originals_location'])
        if _is_same_or_under(originals_key, location_key):
            # Ved indlejrede lokationer vinder den mest specifikke (længste) sti
            if len(location_key) > best_key_length:
                best_pair = pair
                best_key_length = len(location_key)

    if best_pair is None:
        return None

    # Den del af photos_path, der ligger under photo-location ('' eller '/2024/Italien')
    relative_part = originals_stripped[best_key_length:]
    photos_location = best_pair['photo_location']
    if not relative_part:
        return photos_location
    return photos_location.rstrip('/') + relative_part

def getOriginalsPath(photos_path):
    """
    Finder den originals-mappe, der svarer til photos_path, ud fra Settings 'originals_locations'.

    Forudsætter '/' som skilletegn i alle stier.
    Returnerer altid en mappesti (et evt. filnavn i photos_path fjernes).
    Returnerer None, hvis
      - photos_path ikke ligger under nogen konfigureret photo-location, eller
      - photos_path selv ligger i (eller er) en konfigureret originals-location.
    """
    if not photos_path:
        return None

    photos_path = photos_path.replace('\\', '/')

    # Er photos_path en fil, bruges dens mappe
    if os.path.isfile(photos_path):
        photos_path = posixpath.dirname(photos_path)

    photos_key = _path_key(photos_path)
    photos_stripped = photos_path.rstrip('/')

    pairs = [p for p in (Settings.get('originals_locations') or [])
             if p.get('photo_location') and p.get('originals_location')]

    # Stien peger ned i en originals-location -> ingen originals-mappe at returnere
    for pair in pairs:
        if _is_same_or_under(photos_key, _path_key(pair['originals_location'])):
            return None

    best_pair = None
    best_key_length = -1

    for pair in pairs:
        location_key = _path_key(pair['photo_location'])
        if _is_same_or_under(photos_key, location_key):
            # Ved indlejrede lokationer vinder den mest specifikke (længste) sti
            if len(location_key) > best_key_length:
                best_pair = pair
                best_key_length = len(location_key)

    if best_pair is None:
        return None

    # Den del af photos_path, der ligger under photo-location ('' eller '/2024/Italien')
    relative_part = photos_stripped[best_key_length:]
    originals_location = best_pair['originals_location']
    if not relative_part:
        return originals_location
    return originals_location.rstrip('/') + relative_part

def filterAwayOriginals(file_list):
    location_keys = [
        _path_key(p['originals_location'].replace('\\', '/'))
        for p in (Settings.get('originals_locations') or [])
        if p.get('originals_location')
    ]

    def is_original(path):
        key = _path_key(path.replace('\\', '/'))
        return any(_is_same_or_under(key, lk) for lk in location_keys)

    file_list[:] = [f for f in file_list if f and not is_original(f)]
    return file_list
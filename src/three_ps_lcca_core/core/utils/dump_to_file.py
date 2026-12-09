import os
import json


def dump_to_file(name, data, folder="debug"):
    """
    Dumps data to a JSON file inside the given folder (made if missing).

    Parameters:
        name (str): Filename (e.g., 'voc-1.json').
        data (any): Data to dump (dict/list recommended for JSON).
        folder (str | os.PathLike): Folder for the file. Default: 'debug' in the current folder.
    """
    os.makedirs(folder, exist_ok=True)
    file_path = os.path.join(folder, name)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

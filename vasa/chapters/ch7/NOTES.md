# Chapter 7 - Lost, then found (8:00-9:10 slot)

Build (venv with `pip install bpy scipy numpy`; run `python vasa/fetch_assets.py` from vasa/ first):

    cd vasa/chapters/ch7
    python make_film.py --stills     # stills_sheet.png (one frame per shot, 640x360)
    python make_film.py --preview    # out/ch7-preview.mp4 (640x360, 4 samples, with sound)

Only the nine Poly Haven CC0 assets already in ../../licenses.csv are used; no extra assets, so licenses_extra.csv is header-only.
Shot cuts are keyed to word starts in words.json (ElevenLabs eleven_v4, voice Christian, 1 take).
Facts: see script.txt and the report in the session hand-off (4 Sept 1956 date left out: only weakly sourced).

"""Wraps web/index.html (an Artifact page body) into web/play.html, a complete
standalone document you can open from any static web server:
    python3 -m http.server -d TinkerRow/web 8000   ->  http://localhost:8000/play.html
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "..", "web")
body = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
head_end = body.index("</style>") + len("</style>")
doc = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
       "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
       "<style>[hidden]{display:none!important} body{margin:0}</style>\n"
       + body[:head_end] + "\n</head>\n<body>\n" + body[head_end:] + "\n</body>\n</html>\n")
open(os.path.join(WEB, "play.html"), "w", encoding="utf-8").write(doc)
print("wrote web/play.html")

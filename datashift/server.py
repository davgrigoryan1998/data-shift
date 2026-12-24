"""The local web server: serves the game page and runs mission checks on your machine."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import game, live
from .paths import WEB

app = FastAPI(title="Data Shift", docs_url=None, redoc_url=None)


class QuizIn(BaseModel):
    qid: str
    choice: int


class QuestionIn(BaseModel):
    qid: str
    value: int | list[int] | str


class PuzzleIn(BaseModel):
    round: int
    answers: dict[str, str]


class HintIn(BaseModel):
    index: int


class ReviewIn(BaseModel):
    card: str
    choice: int


class ClarifyIn(BaseModel):
    picks: list[str]


class OncallIn(BaseModel):
    id: str
    choice: int | None = None


class InterviewIn(BaseModel):
    card: str
    choice: int


class CodeIn(BaseModel):
    code: str


class AskIn(BaseModel):
    n: int


class ScreenIn(BaseModel):
    company: str


class AnswersIn(BaseModel):
    answers: dict[str, str]


LOCAL_NAMES = {"localhost", "127.0.0.1", "::1"}


def _foreign(method: str, headers) -> str | None:
    """Why a request didn't come from the game's own page, or None if it's fine.

    Listening on 127.0.0.1 keeps other computers out, but not other websites: any page open in the player's browser
    can send requests to this port. Browsers say where a request comes from, so we check that."""
    host = headers.get("host", "")
    try:
        name = urlsplit("//" + host).hostname
    except ValueError:
        name = None
    if name not in LOCAL_NAMES:
        # A website can point its own domain name at 127.0.0.1 (DNS rebinding). Then it could read the answers too.
        return "The game only answers at http://127.0.0.1 or http://localhost."
    origin = headers.get("origin")
    if origin is not None and method not in ("GET", "HEAD") and origin.lower() != f"http://{host}".lower():
        return "This request came from another website, so the game ignored it."
    if headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return "This request came from another website, so the game ignored it."
    return None


def _call(fn, *args):
    try:
        return fn(*args)
    except game.GameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/game")
def get_game():
    return game.payload()


@app.post("/api/missions/{mid}/verify")
def verify(mid: str):
    return _call(game.verify, mid)


@app.post("/api/missions/{mid}/quiz")
def quiz(mid: str, body: QuizIn):
    return _call(game.answer, mid, body.qid, body.choice)


@app.post("/api/missions/{mid}/question")
def question(mid: str, body: QuestionIn):
    return _call(game.answer_question, mid, body.qid, body.value)


@app.post("/api/missions/{mid}/puzzle")
def puzzle(mid: str, body: PuzzleIn):
    return _call(game.solve_puzzle, mid, body.round, body.answers)


@app.post("/api/missions/{mid}/hint")
def hint(mid: str, body: HintIn):
    return _call(game.buy_hint, mid, body.index)


@app.get("/api/missions/{mid}/watch/{n}")
def watch(mid: str, n: int):
    return _call(game.watch, mid, n)


@app.get("/api/doctor")
def doctor():
    from .checks.doctor import diagnose
    return diagnose()


@app.get("/api/company")
def company():
    return game.company_stats()


@app.post("/api/review/answer")
def review_answer(body: ReviewIn):
    return _call(game.review_answer, body.card, body.choice)


@app.post("/api/review/freeze")
def buy_freeze():
    return _call(game.buy_freeze)


@app.post("/api/missions/{mid}/clarify")
def clarify(mid: str, body: ClarifyIn):
    return _call(game.clarify, mid, body.picks)


@app.post("/api/oncall/pick")
def oncall_pick(body: OncallIn):
    return _call(game.oncall_pick, body.id)


@app.post("/api/oncall/answer")
def oncall_answer(body: OncallIn):
    return _call(game.oncall_answer, body.id, body.choice)


@app.post("/api/interview/start")
def interview_start():
    return _call(game.interview_start)


@app.post("/api/interview/answer")
def interview_answer(body: InterviewIn):
    return _call(game.interview_answer, body.card, body.choice)


@app.post("/api/interview/finish")
def interview_finish():
    return _call(game.interview_finish)


# These run the code that the player types on the page. `_foreign` keeps every other website out.
@app.get("/api/live")
def live_overview():
    return live.overview()


@app.get("/api/live/problem/{pid}")
def live_problem(pid: str):
    return _call(live.problem, pid)


@app.post("/api/live/problem/{pid}/start")
def live_start(pid: str):
    return _call(live.start, pid)


@app.post("/api/live/problem/{pid}/stop")
def live_stop(pid: str):
    return _call(live.stop, pid)


@app.post("/api/live/problem/{pid}/ask")
def live_ask(pid: str, body: AskIn):
    return _call(live.ask, pid, body.n)


@app.post("/api/live/problem/{pid}/run")
def live_run(pid: str, body: CodeIn):
    return _call(live.run, pid, body.code)


@app.post("/api/live/problem/{pid}/submit")
def live_submit(pid: str, body: CodeIn):
    return _call(live.submit, pid, body.code)


@app.post("/api/live/problem/{pid}/solution")
def live_solution(pid: str):
    return _call(live.give_up, pid)


@app.post("/api/live/screen/start")
def live_screen_start(body: ScreenIn):
    return _call(live.screen_start, body.company)


@app.post("/api/live/screen/submit/{pid}")
def live_screen_submit(pid: str, body: CodeIn):
    return _call(live.screen_submit, pid, body.code)


@app.post("/api/live/screen/finish")
def live_screen_finish(body: AnswersIn):
    return _call(live.screen_finish, body.answers)


@app.post("/api/portfolio")
def portfolio():
    return _call(game.write_portfolio)


@app.post("/api/reset")
def reset():
    return _call(game.reset)


@app.post("/api/restore")
def restore():
    return _call(game.restore)


@app.middleware("http")
async def own_page_only(request, call_next):
    # Only the API needs this: a link from another site to the game's page itself is harmless.
    why = _foreign(request.method, request.headers) if request.url.path.startswith("/api/") else None
    response = JSONResponse({"detail": why}, status_code=403) if why else await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

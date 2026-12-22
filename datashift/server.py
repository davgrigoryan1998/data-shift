"""The local web server: serves the game page and runs mission checks on your machine."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import game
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


@app.post("/api/portfolio")
def portfolio():
    return _call(game.write_portfolio)


@app.post("/api/reset")
def reset():
    game.reset()
    return {"ok": True}


@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

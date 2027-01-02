"""The local web server: serves the game page and runs mission checks on your machine."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import back, game, jobs, live, pasted, plan, ready, rounds, shortcut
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


class ErrorIn(BaseModel):
    text: str
    code: str = ""          # the query or the script, if the message alone isn't enough


class AskIn(BaseModel):
    n: int


class ScreenIn(BaseModel):
    company: str


class AnswersIn(BaseModel):
    answers: dict[str, str]


class PickIn(BaseModel):
    what: str
    key: str
    value: str | None = None


class JobIn(BaseModel):
    id: str


class TextsIn(BaseModel):
    texts: dict[str, str]


class SaidIn(BaseModel):
    story: str | None = None
    seconds: int = 0
    ticks: list[bool] = []
    picks: list[int] = []


class AdIn(BaseModel):
    text: str = ""
    example: bool = False


class AdChangeIn(BaseModel):
    title: str | None = None
    company: str | None = None
    url: str | None = None
    status: str | None = None


class YouIn(BaseModel):
    years: int | None = None
    skill: str | None = None
    on: bool = True


class HereIn(BaseModel):
    task: str | None = None


class StepsIn(BaseModel):
    done: list[int]


class PlanIn(BaseModel):
    hours: int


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


@app.get("/api/missions/{mid}/memory")
def memory_runs(mid: str):
    return _call(game.memory_runs, mid)


@app.get("/api/missions/{mid}/family")
def class_family(mid: str):
    return _call(game.class_family, mid)


@app.get("/api/missions/{mid}/team")
def team_graph(mid: str):
    return _call(game.team_graph, mid)


@app.get("/api/missions/{mid}/visits")
def app_visits(mid: str):
    return _call(game.app_visits, mid)


@app.get("/api/missions/{mid}/locks")
def open_windows(mid: str):
    return _call(game.open_windows, mid)


@app.get("/api/missions/{mid}/streaks")
def day_streaks(mid: str):
    return _call(game.day_streaks, mid)


@app.get("/api/missions/{mid}/copies")
def player_copies(mid: str):
    return _call(game.player_copies, mid)


@app.get("/api/missions/{mid}/invites")
def friend_invites(mid: str):
    return _call(game.friend_invites, mid)


@app.get("/api/missions/{mid}/experiment")
def page_experiment(mid: str):
    return _call(game.page_experiment, mid)


@app.get("/api/missions/{mid}/revenue")
def money_flow(mid: str):
    return _call(game.money_flow, mid)


@app.get("/api/missions/{mid}/players")
def report_players(mid: str):
    return _call(game.report_players, mid)


@app.get("/api/missions/{mid}/lineage")
def table_map(mid: str):
    return _call(game.table_map, mid)


@app.get("/api/missions/{mid}/columns")
def table_columns(mid: str):
    return _call(game.table_map, mid, True)


@app.get("/api/missions/{mid}/parts")
def table_parts(mid: str):
    return _call(game.table_parts, mid)


@app.get("/api/missions/{mid}/rules")
def table_rules(mid: str):
    return _call(game.table_rules, mid)


@app.get("/api/missions/{mid}/mydata")
def my_data(mid: str):
    return _call(game.my_data, mid)


@app.get("/api/missions/{mid}/one-row")
def one_row(mid: str):
    return _call(game.my_data, mid, True)


@app.get("/api/missions/{mid}/tables")
def promo_tables(mid: str):
    return _call(game.promo_tables, mid)


@app.get("/api/missions/{mid}/watch-file")
def watch_file(mid: str):
    return _call(game.watch_file, mid)


@app.post("/api/missions/{mid}/watch-script")        # a POST, because it runs the player's code: no other website can ask for that
def watch_script(mid: str):
    return _call(game.watch_script, mid)


@app.post("/api/missions/{mid}/sees")                # it runs the player's practice script, when the file is new
def sees(mid: str):
    return _call(game.sees, mid)


@app.post("/api/missions/{mid}/blueprint")           # it starts Terraform with the player's files
def server_plan(mid: str):
    return _call(game.server_plan, mid)


@app.post("/api/missions/{mid}/frames")              # it also runs the player's code
def script_tables(mid: str):
    return _call(game.script_tables, mid)


@app.get("/api/doctor")
def doctor():
    from .checks.doctor import diagnose
    return diagnose()


@app.post("/api/explain")
def explain(body: ErrorIn):
    return pasted.explain(body.text, body.code)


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
@app.get("/api/short/{mid}")
def short_page(mid: str):
    return _call(shortcut.page, mid)


@app.post("/api/short/{mid}/run")
def short_run(mid: str, body: CodeIn):
    return _call(shortcut.run, mid, body.code)


@app.post("/api/short/{mid}/watch")
def short_watch(mid: str, body: CodeIn):
    return _call(shortcut.watch, mid, body.code)


@app.post("/api/short/{mid}/submit")
def short_submit(mid: str, body: CodeIn):
    return _call(shortcut.submit, mid, body.code)


@app.get("/api/live")
def live_overview():
    return {**live.overview(), "rounds": rounds.overview()}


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


@app.post("/api/live/problem/{pid}/watch")
def live_watch(pid: str, body: CodeIn):
    return _call(live.watch, pid, body.code)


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


@app.get("/api/design/{cid}")
def design(cid: str):
    return _call(rounds.design, cid)


@app.post("/api/design/{cid}/start")
def design_start(cid: str):
    return _call(rounds.design_start, cid)


@app.post("/api/design/{cid}/stop")
def design_stop(cid: str):
    return _call(rounds.design_stop, cid)


@app.post("/api/design/{cid}/pick")
def design_pick(cid: str, body: PickIn):
    return _call(rounds.design_pick, cid, body.what, body.key, body.value)


@app.post("/api/design/{cid}/next")
def design_next(cid: str):
    return _call(rounds.design_next, cid)


@app.get("/api/experience")
def experience():
    return rounds.experience()


@app.post("/api/experience/background")
def experience_background(body: JobIn):
    return _call(rounds.background, body.id)


@app.post("/api/experience/story/{iid}")
def experience_story(iid: str, body: TextsIn):
    return _call(rounds.write_story, iid, body.texts)


@app.post("/api/experience/round/start")
def experience_round_start(body: ScreenIn):
    return _call(rounds.round_start, body.company)


@app.post("/api/experience/round/answer")
def experience_round_answer(body: SaidIn):
    return _call(rounds.round_answer, body.story, body.seconds, body.ticks, body.picks)


@app.post("/api/experience/round/stop")
def experience_round_stop():
    return _call(rounds.round_stop)


# Real job ads. They're read here, on this computer, and stay in the save file.
@app.get("/api/ads")
def ads():
    return jobs.overview()


@app.post("/api/ads")
def ads_add(body: AdIn):
    return _call(jobs.add, body.text, body.example)


@app.post("/api/ads/you")
def ads_you(body: YouIn):
    return _call(jobs.you, body.years, body.skill, body.on)


@app.get("/api/ads/{n}")
def ads_view(n: int):
    return _call(jobs.view, n)


@app.post("/api/ads/{n}")
def ads_change(n: int, body: AdChangeIn):
    return _call(jobs.change, n, body.title, body.company, body.url, body.status)


@app.post("/api/ads/{n}/delete")
def ads_delete(n: int):
    return _call(jobs.delete, n)


# The plan: how much time you have, and how long you work. The game counts it here, and tells nobody.
@app.post("/api/here")
def here(body: HereIn):
    return _call(plan.here, body.task)


# After a break: is everything running that this task needs? Only looking. And "I know where I am", which closes the recap.
@app.get("/api/ready/{mid}")
def ready_for(mid: str):
    return _call(ready.look, mid)


@app.post("/api/back/close")
def back_close():
    return _call(back.close)


@app.post("/api/missions/{mid}/steps")
def steps(mid: str, body: StepsIn):
    return _call(plan.steps, mid, body.done)


@app.get("/api/plan")
def plan_page(hours: int | None = None):
    return _call(plan.page, hours)


@app.post("/api/plan")
def plan_choose(body: PlanIn):
    return _call(plan.choose, body.hours)


@app.get("/api/plan/fit")
def plan_fit(minutes: int):
    return _call(plan.fit, minutes)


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

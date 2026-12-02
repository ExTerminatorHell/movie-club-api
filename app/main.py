from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="Movie Club Voting API",
    description="API для голосования за фильм в киноклубе",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MovieCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120, description="Название фильма")
    year: int = Field(..., ge=1895, le=2100, description="Год выпуска")
    genre: str = Field(..., min_length=1, max_length=50, description="Жанр")
    description: str | None = Field(default=None, max_length=500, description="Краткое описание")


class MovieResponse(BaseModel):
    id: int
    title: str
    year: int
    genre: str
    description: str | None
    votes: int
    voters: list[str]


class VoteRequest(BaseModel):
    voter_name: str = Field(..., min_length=1, max_length=60, description="Имя участника киноклуба")


class WinnerResponse(BaseModel):
    winners: list[MovieResponse]
    max_votes: int
    is_tie: bool


movies_db: dict[int, dict] = {}
next_id: int = 1


def reset_db() -> None:
    global movies_db, next_id
    movies_db = {
        1: {
            "id": 1,
            "title": "Начало (Inception)",
            "year": 2010,
            "genre": "Фантастика / Триллер",
            "description": "Специалист по проникновению в сны получает задание внедрить идею.",
            "votes": 2,
            "voters": ["Алексей", "Мария"],
        },
        2: {
            "id": 2,
            "title": "Отель «Гранд Будапешт»",
            "year": 2014,
            "genre": "Комедия / Драма",
            "description": "Приключения консьержа Густава и портье Зеро в Европе между войнами.",
            "votes": 1,
            "voters": ["Дмитрий"],
        },
        3: {
            "id": 3,
            "title": "Интерстеллар",
            "year": 2014,
            "genre": "Фантастика / Драма",
            "description": "Экспедиция исследователей отправляется скспедировать червоточину.",
            "votes": 0,
            "voters": [],
        },
    }
    next_id = 4


reset_db()


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


@app.get("/movies", response_model=list[MovieResponse], tags=["Movies"])
def get_movies():
    return sorted(movies_db.values(), key=lambda m: (-m["votes"], m["id"]))


@app.post("/movies", response_model=MovieResponse, status_code=status.HTTP_201_CREATED, tags=["Movies"])
def add_movie(payload: MovieCreate):
    global next_id
    normalized = payload.title.strip().lower()
    if any(m["title"].strip().lower() == normalized for m in movies_db.values()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Фильм с таким названием уже есть в списке голосования",
        )

    movie = {
        "id": next_id,
        "title": payload.title.strip(),
        "year": payload.year,
        "genre": payload.genre.strip(),
        "description": payload.description.strip() if payload.description else None,
        "votes": 0,
        "voters": [],
    }
    movies_db[next_id] = movie
    next_id += 1
    return movie


@app.post("/movies/{movie_id}/vote", response_model=MovieResponse, tags=["Voting"])
def vote_for_movie(movie_id: int, payload: VoteRequest):
    movie = movies_db.get(movie_id)
    if not movie:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Фильм не найден")

    voter = payload.voter_name.strip()
    if any(v.lower() == voter.lower() for v in movie["voters"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Участник «{voter}» уже голосовал за этот фильм",
        )

    movie["voters"].append(voter)
    movie["votes"] = len(movie["voters"])
    return movie


@app.get("/movies/winner", response_model=WinnerResponse, tags=["Voting"])
def get_winner():
    if not movies_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Список фильмов пуст")

    max_votes = max(m["votes"] for m in movies_db.values())
    winners = [m for m in movies_db.values() if m["votes"] == max_votes]
    return {
        "winners": winners,
        "max_votes": max_votes,
        "is_tie": len(winners) > 1,
    }


@app.delete("/movies/{movie_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Movies"])
def delete_movie(movie_id: int):
    if movie_id not in movies_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Фильм не найден")
    del movies_db[movie_id]
    return None
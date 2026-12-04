from .analytics import router as analytics_router
from .csv_import import router as csv_import_router
from pathlib import Path
from fastapi.responses import FileResponse
from .csv_export import router as csv_router
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .database import connect_db, initialize_database


app = FastAPI(title="IT 요청·장애 관리 도구")
app.include_router(analytics_router)
app.include_router(csv_import_router)
app.include_router(csv_router)

initialize_database()


class RequestCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=1)
    priority: str = "보통"


class RequestStatusUpdate(BaseModel):
    status: Literal["접수", "처리 중", "완료"]

class AssetCreate(BaseModel):
    pc_name: str = Field(min_length=1, max_length=100)
    assigned_to: str = Field(min_length=1, max_length=100)
    operating_system: str = Field(min_length=1, max_length=100)

@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/requests")
def get_requests(
    status: str | None = None,
    category: str | None = None,
    q: str | None = None,
):
    connection = connect_db()

    try:
        conditions = []
        parameters = []

        if status:
            conditions.append("status = ?")
            parameters.append(status)

        if category:
            conditions.append("category = ?")
            parameters.append(category)

        if q and q.strip():
            keyword = f"%{q.strip()}%"
            conditions.append(
                "(title LIKE ? OR category LIKE ? OR description LIKE ?)"
            )
            parameters.extend([keyword, keyword, keyword])

        query = "SELECT * FROM requests"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY id DESC"

        rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


@app.post("/requests", status_code=201)
def create_request(request: RequestCreate):
    connection = connect_db()

    try:
        cursor = connection.execute(
            """
            INSERT INTO requests (title, category, description, priority)
            VALUES (?, ?, ?, ?)
            """,
            (request.title, request.category, request.description, request.priority),
        )
        connection.commit()

        row = connection.execute(
            "SELECT * FROM requests WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return dict(row)
    finally:
        connection.close()


@app.patch("/requests/{request_id}/status")
def update_request_status(request_id: int, request: RequestStatusUpdate):
    connection = connect_db()

    try:
        existing = connection.execute(
            "SELECT * FROM requests WHERE id = ?",
            (request_id,),
        ).fetchone()

        if existing is None:
            raise HTTPException(
                status_code=404,
                detail="해당 요청을 찾을 수 없습니다.",
            )

        connection.execute(
            "UPDATE requests SET status = ? WHERE id = ?",
            (request.status, request_id),
        )
        connection.commit()

        updated = connection.execute(
            "SELECT * FROM requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        return dict(updated)
    finally:
        connection.close()
@app.post("/assets", status_code=201)
def create_asset(asset: AssetCreate):
    connection = connect_db()

    try:
        cursor = connection.execute(
            """
            INSERT INTO assets (pc_name, assigned_to, operating_system)
            VALUES (?, ?, ?)
            """,
            (asset.pc_name, asset.assigned_to, asset.operating_system),
        )
        connection.commit()

        row = connection.execute(
            "SELECT * FROM assets WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return dict(row)
    finally:
        connection.close()

@app.get("/assets")
def list_assets():
    connection = connect_db()

    try:
        rows = connection.execute(
            "SELECT * FROM assets ORDER BY id DESC"
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        connection.close()
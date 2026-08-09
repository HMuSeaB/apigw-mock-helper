"""Legado 用户系统 API —— 注册/登录/书架。"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from services import auth
from services.source_seo import list_source_descs
from persistence import db

router = APIRouter(prefix="/api.php/users", tags=["users"])


class RegisterBody(BaseModel):
    mobile: str
    nickname: str
    password: str
    shareCode: str = ""


class LoginBody(BaseModel):
    mobile: str
    password: str


class ShelfBody(BaseModel):
    bookId: str


class ShelfDeleteBody(BaseModel):
    ids: List[int]


@router.post("/register")
def register(body: RegisterBody):
    if not body.mobile or not body.nickname or not body.password:
        raise HTTPException(400, detail="nickname, mobile, password 不能为空")
    if db.user_by_mobile(body.mobile):
        raise HTTPException(400, detail="手机号已注册")
    uid = db.create_user(body.mobile, body.nickname, "", auth.hash_password(body.password))
    return {"msg": "Success", "data": {"userId": uid}}


@router.post("/login")
def login(body: LoginBody):
    user = db.user_by_mobile(body.mobile)
    if not user or not auth.verify_password(body.password, user["password"]):
        raise HTTPException(401, detail="手机号或密码错误")
    token = auth.issue_token()
    db.save_session(user["uid"], token)
    return {
        "msg": "Success",
        "data": {"userId": user["uid"], "token": token},
    }


@router.post("/getSheet")
def get_sheet(uid: Optional[int] = Depends(auth.resolve_uid)):
    if not uid:
        return {"data": None, "msg": "未登录"}
    shelves = db.list_shelf(uid)
    return {
        "data": [
            {
                "id": str(s["id"]),
                "book_id": s["book_id"],
                "book_author": s["book_author"] or "",
                "book_intro": s["book_intro"] or "",
                "book_lastchapter": s["book_lastchapter"] or "",
                "book_name": s["book_name"],
                "book_pic": s["book_pic"] or "",
                "sheetId": str(s["id"]),
                "categoryName": "我的书架",
            }
            for s in shelves
        ],
        "msg": "",
    }


@router.post("/addSheet")
def add_shelf(body: ShelfBody, uid: Optional[int] = Depends(auth.resolve_uid)):
    if not uid:
        raise HTTPException(401, detail="未登录")
    book = db.get_book(body.bookId)
    if not book:
        raise HTTPException(404, detail="书籍未入库，请先搜索后重试")
    sid = db.add_to_shelf(uid, body.bookId, "local", **book)
    return {"msg": "Success", "data": {"sheetId": sid}}


@router.post("/sheetSetDelete")
def sheet_set_delete(body: ShelfDeleteBody, uid: Optional[int] = Depends(auth.resolve_uid)):
    if not uid:
        raise HTTPException(401, detail="未登录")
    removed = db.remove_from_shelf(uid, body.ids)
    return {"msg": f"移除 {removed} 本书", "data": None}

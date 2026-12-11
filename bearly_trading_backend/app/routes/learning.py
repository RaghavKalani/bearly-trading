from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import database, models
from datetime import datetime
from app.crud import evaluate_achievements

router = APIRouter(prefix="/learning", tags=["Learning"])

@router.get("/modules")
def get_learning_modules(db: Session = Depends(database.get_db)):
    modules = db.query(models.LearningModule).order_by(models.LearningModule.id).all()
    return [{
        "id": module.id, "title": module.title, "description": module.description,
        "difficulty": module.difficulty, "estimated_minutes": module.estimated_minutes,
        "takeaway": module.takeaway, "lessons": module.lessons
    } for module in modules]

@router.get("/progress/{user_id}")
def get_learning_progress(user_id: int, db: Session = Depends(database.get_db)):
    modules = db.query(models.LearningModule).order_by(models.LearningModule.id).all()
    result = []
    for module in modules:
        progress = db.query(models.LearningProgress).filter_by(
            user_id=user_id, module_id=module.id
        ).first()
        completed_ids = progress.completed_lesson_ids if progress else []
        previous_complete = True
        if module.id > 1:
            previous = db.query(models.LearningProgress).filter_by(
                user_id=user_id, module_id=module.id - 1
            ).first()
            previous_complete = bool(previous and previous.completed)
        result.append({
            "module_id": module.id, "title": module.title,
            "completed_lesson_ids": completed_ids,
            "percent_complete": progress.percent_complete if progress else 0.0,
            "completed": progress.completed if progress else False,
            "completed_at": progress.completed_at.isoformat() if progress and progress.completed_at else None,
            "available": module.id == 1 or previous_complete,
        })
    return result

@router.post("/progress/{user_id}/lessons/{lesson_id}/complete")
def complete_lesson(user_id: int, lesson_id: str, db: Session = Depends(database.get_db)):
    try:
        module_id, lesson_number = map(int, lesson_id.split("-", 1))
    except Exception:
        raise HTTPException(status_code=400, detail="lesson_id must look like 1-1")
    module = db.query(models.LearningModule).filter_by(id=module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Learning module not found")
    lesson = next((item for item in module.lessons if item["id"] == lesson_id), None)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    if module_id > 1:
        previous = db.query(models.LearningProgress).filter_by(
            user_id=user_id, module_id=module_id - 1
        ).first()
        if not previous or not previous.completed:
            raise HTTPException(status_code=403, detail="Complete the previous module first")
    progress = db.query(models.LearningProgress).filter_by(
        user_id=user_id, module_id=module_id
    ).first()
    if not progress:
        progress = models.LearningProgress(user_id=user_id, module_id=module_id,
                                           completed_lesson_ids=[], percent_complete=0.0)
        db.add(progress)
        db.flush()
    completed = list(progress.completed_lesson_ids or [])
    if lesson_id not in completed:
        completed.append(lesson_id)
    completed = sorted(set(completed))
    progress.completed_lesson_ids = completed
    progress.percent_complete = round(len(completed) * 100.0 / len(module.lessons), 2)
    progress.completed = len(completed) == len(module.lessons)
    progress.updated_at = datetime.utcnow()
    if progress.completed:
        progress.completed_at = progress.completed_at or datetime.utcnow()
    db.commit()
    newly_unlocked = evaluate_achievements(db, user_id)
    db.commit()
    db.refresh(progress)
    return {
        "module_id": module_id, "lesson_id": lesson_id,
        "completed_lesson_ids": progress.completed_lesson_ids,
        "percent_complete": progress.percent_complete,
        "completed": progress.completed,
        "newly_unlocked_achievements": newly_unlocked,
    }

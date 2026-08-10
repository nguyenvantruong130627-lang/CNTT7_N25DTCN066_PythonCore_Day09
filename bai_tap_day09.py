from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Column, Float, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# =========================================================
# 1. CẤU HÌNH DATABASE (MySQL Workbench)
# =========================================================
# Thay 'root' và '123456' bằng user/password MySQL thực tế của bạn
DATABASE_URL = "mysql+pymysql://root:123456@localhost:3306/library_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Dependency Injection lấy Session làm việc với CSDL
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# =========================================================
# 2. SQLALCHEMY MODEL
# =========================================================
class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(255), nullable=False)
    author = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Integer, default=0)


# Tự động tạo bảng trong MySQL khi chạy server
Base.metadata.create_all(bind=engine)


# =========================================================
# 3. PYDANTIC SCHEMAS
# =========================================================
class BookBase(BaseModel):
    title: str
    author: str
    price: float
    quantity: int = 0


class BookCreate(BookBase):
    pass


# Bài 1.1: Schema cập nhật thông tin sách (Cho phép gửi từng trường tùy chọn)
class BookUpdate(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    price: Optional[float] = None
    quantity: Optional[int] = None


class BookResponse(BookBase):
    id: int

    class Config:
        from_attributes = True


# =========================================================
# 4. SERVICE LAYER (Tách biệt logic xử lý dữ liệu)
# =========================================================
class BookService:

    @staticmethod
    def get_book_by_id(db: Session, book_id: int) -> Optional[Book]:
        return db.query(Book).filter(Book.id == book_id).first()

    # Bài 1.2: Hàm Service update_book
    @staticmethod
    def update_book(
        db: Session, book_id: int, book_in: BookUpdate
    ) -> Optional[Book]:
        db_book = db.query(Book).filter(Book.id == book_id).first()
        if not db_book:
            return None

        # Sử dụng model_dump(exclude_unset=True) chỉ lấy các trường client thực sự truyền lên
        update_data = book_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_book, field, value)

        db.commit()
        db.refresh(db_book)
        return db_book

    # Bài 2.1: Hàm Service delete_book
    @staticmethod
    def delete_book(db: Session, book_id: int) -> bool:
        db_book = db.query(Book).filter(Book.id == book_id).first()
        if not db_book:
            return False

        db.delete(db_book)
        db.commit()
        return True


# =========================================================
# 5. API ROUTERS (Khai báo Endpoints & Dependency Injection)
# =========================================================
app = FastAPI(title="Library Management - Day 9 Service CRUD")


# Hàm seed dữ liệu mẫu ban đầu nếu bảng còn trống
@app.on_event("startup")
def startup_seed_data():
    db = SessionLocal()
    if db.query(Book).count() == 0:
        raw_dataset = [
            Book(
                id=1,
                title="Lập Trình Python Cơ Bản",
                author="Nguyễn Văn An",
                price=120000.0,
                quantity=15,
            ),
            Book(
                id=2,
                title="FastAPI Web Architecture",
                author="Trần Thị Bình",
                price=250000.0,
                quantity=8,
            ),
            Book(
                id=3,
                title="MySQL & SQLAlchemy Masterclass",
                author="Lê Hoàng Cường",
                price=180000.0,
                quantity=20,
            ),
        ]
        db.add_all(raw_dataset)
        db.commit()
    db.close()


# Endpoint bổ trợ: Lấy danh sách toàn bộ sách
@app.get("/books", response_model=List[BookResponse])
def get_all_books(db: Session = Depends(get_db)):
    return db.query(Book).all()


# Bài 1.3: Router API PUT /books/{id}
@app.put("/books/{id}", response_model=BookResponse)
def update_book_endpoint(
    id: int, book_in: BookUpdate, db: Session = Depends(get_db)
):
    updated_book = BookService.update_book(db=db, book_id=id, book_in=book_in)
    if not updated_book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sách không tồn tại trong hệ thống",
        )
    return updated_book


# Bài 2.2: Router API DELETE /books/{id}
@app.delete("/books/{id}")
def delete_book_endpoint(id: int, db: Session = Depends(get_db)):
    success = BookService.delete_book(db=db, book_id=id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sách không tồn tại trong hệ thống",
        )
    return {"message": f"Đã xóa thành công sách ID {id}"}


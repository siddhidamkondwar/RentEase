from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import auth, admin, appliances, rentals, payments, wishlists

app = FastAPI(title="RentEase AI API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(appliances.router)
app.include_router(rentals.router)
app.include_router(payments.router)
app.include_router(wishlists.router)


@app.get("/")
def root():
    return {"message": "RentEase AI backend is running"}


@app.get("/health")
def health():
    return {"status": "ok"}

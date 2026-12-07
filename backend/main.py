from fastapi import FastAPI,HTTPException,Depends,Request,status
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
import os
import json


#imports that may be shifted
from core_logic.Data.schemas import UserCreate, UserResponse, Token


# Database imports 
from core_logic.Data.database import User, Base, engine, SessionLocal
from sqlalchemy.orm import Session 
from sqlalchemy.exc import SQLAlchemyError


# <----------------------------------------------------------------Authentication--------------------------------------------------->
# Imports for registration and login using jwt tokens 
from fastapi.security import OAuth2PasswordRequestForm,OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
# <--------------------------------------------------------------------------------------------------------------------------------->



load_dotenv()
app = FastAPI(title  = "Miraat")
Base.metadata.create_all(bind=engine)
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")
BASE_URL = os.getenv("BASE_URL")



# <---------------------------------------------------------------- SECRET KEY ----------------------------------------------------->
# Secret key for JWT signing
SECRET_KEY = os.getenv("SECRET_KEY")
os.environ["SECRET_KEY"] = SECRET_KEY 
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# <--------------------------------------------------------------------------------------------------------------------------------->





# TODO: To be shifted in utilities 
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# Dependency to get database session
def get_db():
    try:
        db = SessionLocal()
        yield db
    except SQLAlchemyError as e:
        print(f"Database error: {e}")
        raise
    finally:
        db.close()




# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins, or specify your domain
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)





# Rendering html paegs 
@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("homepage.html", {"request": request})




# <----------------------------------------------------------------------- Helpline --------------------------------------------------------------------------->
@app.get("/helplines")
async def get_helplines(request: Request):
    try:
        file_path = os.path.join(os.getcwd(), 'core_logic','Accessories', 'helplines.json')
        with open(file_path, 'r') as file:
            data = json.load(file)

        helplines = data.get("helplines", {})

    except Exception as e:
        return {"error": str(e)}

    # Pass helpline data to the template
    return templates.TemplateResponse("helplines.html", {"request": request, "helplines": helplines})
# <------------------------------------------------------------------------------------------------------------------------------------------------------------->
    

# <----------------------------------------------------------------------- About Section --------------------------------------------------------------------------->
@app.get("/about")
async def about(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})
# <------------------------------------------------------------------------------------------------------------------------------------------------------------->




#<----------------------------------------------------------- Login related utility funtions --------------------------------------------------------------------> 
def get_user_by_username(db: Session, username: str):
    return db.query(User).filter(User.name == username).first()


def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def create_user(db: Session, user: UserCreate):
    # Hash the password before storing
    hashed_password = pwd_context.hash(user.hashed_password)
    
    db_user = User(
        name=user.name,
        age=user.age,
        gender = user.gender,
        email=user.email,
        hashed_password=hashed_password  # Use the hashed password
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user





def authenticate_user(db: Session, username: str, password: str):
    user = get_user_by_username(db, username)
    if not user:
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user



def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt





# User authentication 

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    user = get_user_by_username(db, username)
    if user is None:
        raise credentials_exception
    return user





# <---------------------------------------------------------- login system ---------------------------------------------------------------------------------------->



@app.get("/login")
async def login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})






@app.post("/register", response_model=UserResponse)
def register(user: UserCreate, db: Session = Depends(get_db)):
    # Check if username already exists
    existing_user = get_user_by_username(db, user.name)
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )
    
    # Create new user
    created_user = create_user(db, user)
    
    # Return response matching UserResponse model
    return {
        "name": created_user.name,  # Add this line
        "email": created_user.email,
        "message": "User registered successfully"
    }






@app.post("/token", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password)  # Use username instead of name
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.name})
    return {"access_token": access_token,"username":user.name,"age":user.age,"gender":user.gender,"token_type": "bearer"}





# <----------------------------------------------------------------------------  History Section ------------------------------------------------------------------------------------------------------------------->


@app.get("/history")
async def assessment(request: Request):
    return templates.TemplateResponse("history.html", {"request": request})



# <---  PHASE  2 ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------->
from app.api.v1 import ui as ui_api
from app.api.v1 import history as history_api
from app.services.conversation_service import ConversationService
from app.services.triage_service import TriageService
from app.services.assessment_service import AssessmentService
from app.services.report_service import FinalReportService
from app.services.security_service import EncryptionService


# Getting the json data
KB_PATH = os.path.join(os.path.dirname(__file__), 'core_logic', 'Assessment','mapping.json')
ABBR_PATH = os.path.join(os.path.dirname(__file__), 'core_logic', 'Assessment','abbreviation_map.json')
TESTDATA_PATH = os.path.join(os.path.dirname(__file__), 'core_logic', 'Assessment','test_data.json')

try:
    with open(KB_PATH) as f:
        KNOWLEDGE_BASE = json.load(f)["Mental_Health_Tests"]
    print("Knowledge Base loaded successfully.")
except FileNotFoundError:
    print(f"FATAL ERROR: Knowledge Base file not found at {KB_PATH}")
    KNOWLEDGE_BASE = {} # App will still run but with limited functionality


try:
    with open(ABBR_PATH) as f:
        ABBREVIATION_MAP = json.load(f)
    print("Abbreviation Map loaded successfully.")
except FileNotFoundError:
    print(f"FATAL ERROR: Abbreviation Map file not found at {ABBR_PATH}")
    ABBREVIATION_MAP = {} # App will still run but with limited functionality


try:
    with open(TESTDATA_PATH) as f:
        TEST_DATA = json.load(f)
    print("Test Data loaded successfully.")
except FileNotFoundError:
    print(f"FATAL ERROR: Test Data file not found at {TESTDATA_PATH}")
    TEST_DATA = {} # App will still run but with limited functionality



# These are the single, shared instances of each service used by the API.
conversation_service_instance = ConversationService(knowledge_base=KNOWLEDGE_BASE)
triage_service_instance = TriageService(categories=list(KNOWLEDGE_BASE.keys()))
report_service_instance = FinalReportService()
encryption_service_instance = EncryptionService()

# --- Dependency Injection Wiring ---
# This is how we provide the live service instance to our API endpoints.
# It overrides the placeholder function in conversation.py.
def get_conversation_service_instance_override():
    return conversation_service_instance

def get_triage_service_instance_override(): 
    return triage_service_instance

def get_assessment_service_instance_override(db: Session = Depends(get_db)):
    return AssessmentService(knowledge_base=KNOWLEDGE_BASE, test_data=TEST_DATA, abbr_map=ABBREVIATION_MAP, report_service=report_service_instance,db_session=db, encryption_service=encryption_service_instance) 

def get_report_service_instance_override():
    return report_service_instance

def get_encryption_service_instance_override():
    return encryption_service_instance

app.dependency_overrides[ui_api.get_report_service] = get_report_service_instance_override
app.dependency_overrides[ui_api.get_convo_service] = get_conversation_service_instance_override
app.dependency_overrides[ui_api.get_triage_service] = get_triage_service_instance_override
app.dependency_overrides[ui_api.get_assessment_service] = get_assessment_service_instance_override
app.dependency_overrides[history_api.get_encryption_service] = get_encryption_service_instance_override 
app.dependency_overrides[history_api.get_report_service] = get_report_service_instance_override



app.include_router(ui_api.router, prefix="/ui", tags=["UI - Presentation"])
app.include_router(history_api.router, prefix="/api/v1/history", tags=["History"])

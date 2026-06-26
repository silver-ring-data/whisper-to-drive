import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
CREDENTIALS_PATH = os.path.join(os.path.dirname(__file__), "credentials.json")
TOKEN_PATH = os.path.join(os.path.dirname(__file__), "token.json")


def _get_service():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_PATH):
                raise FileNotFoundError(
                    "credentials.json 파일이 없습니다.\n"
                    "Google Cloud Console에서 OAuth 클라이언트 ID를 생성하고\n"
                    "credentials.json을 프로젝트 루트에 넣어주세요."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("drive", "v3", credentials=creds)


def upload_text(content: str, filename: str, folder_id: str) -> str:
    """Upload text content as a file to Google Drive. Returns the file URL."""
    service = _get_service()

    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False,
                                     encoding="utf-8") as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        file_metadata = {"name": filename, "parents": [folder_id]}
        media = MediaFileUpload(tmp_path, mimetype="text/plain; charset=utf-8")
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id, webViewLink"
        ).execute()
    finally:
        os.unlink(tmp_path)

    return file.get("webViewLink", "")


def get_folder_id_from_url(url_or_id: str) -> str:
    """Extract folder ID from Google Drive URL or return as-is if already an ID."""
    if "drive.google.com" in url_or_id:
        # https://drive.google.com/drive/folders/<FOLDER_ID>
        parts = url_or_id.rstrip("/").split("/")
        return parts[-1]
    return url_or_id.strip()

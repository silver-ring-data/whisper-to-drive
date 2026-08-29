import io
import os
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
CREDENTIALS_PATH = os.path.join(os.path.dirname(__file__), "credentials.json")
TOKEN_PATH = os.path.join(os.path.dirname(__file__), "token.json")


def _run_auth_flow():
    if not os.path.exists(CREDENTIALS_PATH):
        raise FileNotFoundError(
            "credentials.json 파일이 없습니다.\n"
            "Google Cloud Console에서 OAuth 클라이언트 ID를 생성하고\n"
            "credentials.json을 프로젝트 루트에 넣어주세요."
        )
    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
    return flow.run_local_server(port=0)


def _get_service():
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                # 갱신 토큰이 만료·폐기된 경우(OAuth 동의 화면이 '테스트' 상태면 7일 후 만료).
                # 저장된 토큰을 버리고 브라우저 인증을 다시 진행한다.
                creds = _run_auth_flow()
        else:
            creds = _run_auth_flow()
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("drive", "v3", credentials=creds)


def upload_text(content: str, filename: str, folder_id: str, mimetype: str = "text/plain; charset=utf-8") -> str:
    """Upload text content as a file to Google Drive. Returns the file URL."""
    service = _get_service()

    file_metadata = {"name": filename, "parents": [folder_id]}
    media = MediaIoBaseUpload(
        io.BytesIO(content.encode("utf-8")),
        mimetype=mimetype,
    )
    file = service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id, webViewLink",
    ).execute()

    return file.get("webViewLink", "")


def get_folder_id_from_url(url_or_id: str) -> str:
    """Extract folder ID from Google Drive URL or return as-is if already an ID."""
    if "drive.google.com" in url_or_id:
        # https://drive.google.com/drive/folders/<FOLDER_ID>
        parts = url_or_id.rstrip("/").split("/")
        return parts[-1]
    return url_or_id.strip()

# ScopeView

Windows용 USB 현미경 뷰어입니다. 실시간 미리보기, 본체 SNAP 버튼을 이용한 사진 저장, 동영상 녹화, 회전, 측정과 보정 기능을 제공합니다.

## 실행과 패키징

Windows x64, Python 3.14, .NET Framework 4.x 컴파일러가 필요합니다. 저장소 루트에서 실행합니다.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Build-Camera.ps1
.\.venv\Scripts\python.exe scope.py
```

카메라 보조 프로그램을 빌드할 때 [DirectShowLib 1.0.0](https://www.nuget.org/packages/DirectShowLib/1.0.0)을 내려받아 DLL의 SHA-256을 확인합니다. 로컬 패키지는 `-Package` 옵션으로 지정할 수 있습니다. 배포 시 DirectShowLib 및 PySide6 등 의존성의 라이선스를 확인하세요.

단일 실행 파일은 `.\.venv\Scripts\python.exe -m PyInstaller ScopeView.spec`으로 생성합니다. 결과는 `dist/ScopeView.exe`입니다.

## 사용 전 확인

- 개발 장치는 640×480 Genesys 계열 현미경입니다. 다른 카메라의 SNAP 버튼과 영상 형식은 별도 검증이 필요합니다.
- 실제 길이를 읽으려면 눈금자로 먼저 보정하고 렌즈 배율이나 거리가 바뀔 때 다시 보정하세요.
- `test_lab.py`는 실제 장치와 쓰기 가능한 테스트 폴더가 필요합니다. 개인 사진, 녹화 파일, 설정, 빌드 결과는 제외했습니다.

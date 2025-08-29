import os
import time
import logging
import json
import requests
from datetime import datetime
from typing import Dict, Any, Optional, List
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions

# Removed DesiredCapabilities import - deprecated in Selenium 4.x
from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
)
from django.conf import settings

# Google Drive API imports
try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError

    GOOGLE_DRIVE_AVAILABLE = True
except ImportError:
    GOOGLE_DRIVE_AVAILABLE = False

logger = logging.getLogger(__name__)


class SeleniumDriverManager:
    """
    Manages Selenium WebDriver instances for automation tasks.
    """

    def __init__(self):
        self.driver: Optional[webdriver.Remote] = None
        self.wait: Optional[WebDriverWait] = None
        self.current_download_folder: Optional[str] = None

        # Google Sheets configuration - these should be set as environment variables
        self.google_sheets_webhook_url = os.getenv("GOOGLE_SHEETS_WEBHOOK_URL")
        self.google_sheets_id = os.getenv("GOOGLE_SHEETS_ID")
        self.google_sheets_enabled = bool(
            self.google_sheets_webhook_url or self.google_sheets_id
        )

        # Google Drive configuration
        self.google_drive_service_account_path = os.getenv(
            "GOOGLE_DRIVE_SERVICE_ACCOUNT_PATH"
        )
        self.google_drive_folder_id = os.getenv(
            "GOOGLE_DRIVE_FOLDER_ID"
        )  # Optional: specific folder to upload to
        self.google_drive_enabled = bool(
            GOOGLE_DRIVE_AVAILABLE and self.google_drive_service_account_path
        )
        self.drive_service = None

    def create_driver(
        self, headless: bool = True, timeout: int = 60
    ) -> webdriver.Remote:
        """
        Create a new WebDriver instance connected to Selenium Grid.
        """
        try:
            chrome_options = ChromeOptions()

            if headless:
                chrome_options.add_argument("--headless")

            # Security and performance options for containerized environments
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--disable-plugins")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_argument("--disable-web-security")
            chrome_options.add_argument("--allow-running-insecure-content")
            chrome_options.add_argument("--window-size=1600,900")
            chrome_options.add_argument("--remote-debugging-port=9222")  # Enable CDP

            # Additional stability options for Selenium Grid
            chrome_options.add_argument("--disable-background-timer-throttling")
            chrome_options.add_argument("--disable-backgrounding-occluded-windows")
            chrome_options.add_argument("--disable-renderer-backgrounding")
            chrome_options.add_argument("--disable-features=TranslateUI")
            chrome_options.add_argument("--disable-ipc-flooding-protection")

            # Download-specific arguments - MAXIMUM AGGRESSION to prevent dialogs
            chrome_options.add_argument("--disable-popup-blocking")
            chrome_options.add_argument("--disable-default-apps")
            chrome_options.add_argument("--enable-automation")
            chrome_options.add_argument("--disable-save-password-bubble")
            chrome_options.add_argument("--disable-translate")
            chrome_options.add_argument("--disable-infobars")
            chrome_options.add_argument("--disable-notifications")
            chrome_options.add_argument("--disable-hang-monitor")
            chrome_options.add_argument("--disable-client-side-phishing-detection")
            chrome_options.add_argument("--disable-component-update")
            chrome_options.add_argument("--disable-domain-reliability")
            chrome_options.add_argument("--disable-default-browser-check")
            chrome_options.add_argument("--no-first-run")
            chrome_options.add_argument("--no-default-browser-check")
            chrome_options.add_argument("--force-device-scale-factor=1")
            chrome_options.add_argument("--aggressive-cache-discard")
            chrome_options.add_argument("--disable-background-downloads")
            chrome_options.add_argument("--disable-download-notification")
            chrome_options.add_argument(
                "--disable-component-extensions-with-background-pages"
            )
            chrome_options.add_argument("--disable-extensions-file-access-check")
            chrome_options.add_argument("--disable-extensions-http-throttling")
            chrome_options.add_argument("--disable-permissions-api")
            chrome_options.add_argument("--disable-prompt-on-repost")

            # CRITICAL: Use persistent user data directory to remember settings
            chrome_options.add_argument("--user-data-dir=/home/seluser/.chrome-profile")
            chrome_options.add_argument("--profile-directory=Default")

            # ADDITIONAL aggressive download flags
            chrome_options.add_argument("--allow-file-access-from-files")
            chrome_options.add_argument("--disable-file-system")
            chrome_options.add_argument("--disable-background-networking")
            chrome_options.add_argument("--disable-sync")
            chrome_options.add_argument("--disable-translate-ranker-service")
            chrome_options.add_argument("--disable-translate-new-ux")
            chrome_options.add_argument("--disable-background-timer-throttling")
            chrome_options.add_argument("--disable-backgrounding-occluded-windows")
            chrome_options.add_argument("--disable-renderer-backgrounding")
            chrome_options.add_argument(
                "--disable-features=TranslateUI,BlinkGenPropertyTrees"
            )
            chrome_options.add_argument("--run-all-compositor-stages-before-draw")
            chrome_options.add_argument("--disable-ipc-flooding-protection")
            chrome_options.add_argument("--disable-threaded-animation")
            chrome_options.add_argument("--disable-threaded-scrolling")
            chrome_options.add_argument("--disable-in-process-stack-traces")
            chrome_options.add_argument("--disable-histogram-customizer")
            chrome_options.add_argument("--disable-gl-extensions")
            chrome_options.add_argument("--disable-composited-antialiasing")
            chrome_options.add_argument("--disable-canvas-aa")
            chrome_options.add_argument("--disable-3d-apis")
            chrome_options.add_argument("--disable-accelerated-2d-canvas")
            chrome_options.add_argument("--disable-accelerated-jpeg-decoding")
            chrome_options.add_argument("--disable-accelerated-mjpeg-decode")
            chrome_options.add_argument("--disable-app-list-dismiss-on-blur")
            chrome_options.add_argument("--disable-accelerated-video-decode")
            # chrome_options.add_argument("--disable-images")  # Disabled to show captcha images

            # Download preferences
            # Chrome downloads to this path in the chrome container
            chrome_download_dir = "/home/seluser/downloads"

            # User agent to avoid detection
            chrome_options.add_argument(
                "--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )

            # Comprehensive download handling arguments

            # ULTRA-AGGRESSIVE preferences to eliminate ALL download prompts
            prefs = {
                "download.default_directory": chrome_download_dir,
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "download.extensions_to_open": "",
                "download.open_pdf_in_system_reader": False,
                # Safe browsing - disable completely to prevent warnings
                "safebrowsing.enabled": False,
                "safebrowsing.disable_download_protection": True,
                # Popups and notifications
                "profile.default_content_settings.popups": 0,
                "profile.default_content_setting_values.notifications": 2,
                # Download permissions - allow everything
                "profile.default_content_setting_values.automatic_downloads": 1,
                "profile.content_settings.exceptions.automatic_downloads.*.setting": 1,
                "profile.managed_default_content_settings.automatic_downloads": 1,
                # File handling
                "browser.helperApps.neverAsk.saveToDisk": "*/*",
                "browser.download.folderList": 2,
                "browser.download.manager.showWhenStarting": False,
                "browser.download.dir": chrome_download_dir,
                # PDF handling
                "plugins.always_open_pdf_externally": False,
                "plugins.plugins_disabled": ["Chrome PDF Viewer"],
                # Security overrides
                "profile.default_content_setting_values.mixed_script": 1,
                "profile.default_content_setting_values.media_stream": 1,
                "profile.default_content_setting_values.protocol_handlers": 1,
                # Disable various prompts
                "profile.password_manager_enabled": False,
                "credentials_enable_service": False,
                "password_manager_enabled": False,
                "autofill.credit_card_enabled": False,
                "autofill.profile_enabled": False,
                "translate_enabled": False,
                "default_apps": False,
                # Images (allow for captcha)
                "profile.default_content_setting_values.images": 1,
                "profile.managed_default_content_settings.images": 1,
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "savefile.default_directory": chrome_download_dir,
                # Also add these for better coverage:
                "browser.helperApps.neverAsk.openFile": "",
                "browser.download.manager.alertOnEXEOpen": False,
                "browser.download.manager.closeWhenDone": True,
                "browser.download.manager.focusWhenStarting": False,
                "browser.download.manager.useWindow": False,
                "browser.download.manager.showAlertOnComplete": False,
                # MAXIMUM AGGRESSION - Force all downloads to never prompt
                "download.extensions_to_open": "*",
                "download.open_pdf_in_system_reader": False,
                "plugins.always_open_pdf_externally": False,
                "download.default_directory": chrome_download_dir,
                "savefile.default_directory": chrome_download_dir,
                # Block ALL prompts and notifications
                "profile.default_content_setting_values.automatic_downloads": 1,
                "profile.managed_default_content_settings.automatic_downloads": 1,
                "profile.default_content_settings.exceptions.automatic_downloads": {
                    "*": {"setting": 1}
                },
                # File type associations - never ask
                "download.directory_upgrade": True,
                "download.prompt_for_download": False,
                # Security - allow everything
                "profile.default_content_setting_values.mixed_script": 1,
                "profile.default_content_setting_values.unsafe_content": 1,
                # Extra coverage for stubborn sites
                "browser.helperApps.neverAsk.openFile": "*/*",
                "browser.helperApps.neverAsk.saveToDisk": "application/pdf,application/octet-stream,application/x-winexe,application/x-ms-dos-executable,application/exe,application/x-exe,application/dos-exe,vms/exe,application/x-winexe,application/msdos-windows,*/*",
            }
            chrome_options.add_experimental_option("prefs", prefs)

            chrome_options.add_experimental_option("useAutomationExtension", False)
            chrome_options.add_experimental_option(
                "excludeSwitches", ["enable-automation"]
            )

            # Modern Selenium 4.x approach - capabilities are handled automatically
            # Set browser name and platform for Selenium Grid
            chrome_options.set_capability("browserName", "chrome")
            chrome_options.set_capability("platformName", "linux")

            # Connect to Selenium Grid
            hub_url = f"http://{settings.SELENIUM_HUB_HOST}:{settings.SELENIUM_HUB_PORT}/wd/hub"

            # Modern Selenium 4.x initialization - only use options parameter
            logger.info(f"Connecting to Selenium Grid at: {hub_url}")
            logger.info(
                f"Chrome options configured with {len(chrome_options.arguments)} arguments"
            )

            self.driver = webdriver.Remote(
                command_executor=hub_url,
                options=chrome_options,
                keep_alive=True,
            )

            # CDP commands not available in Remote WebDriver - using Chrome prefs instead

            # Check if directory is writable

            test_file = os.path.join(chrome_download_dir, "test_write.tmp")
            try:
                with open(test_file, "w") as f:
                    f.write("test")
                os.remove(test_file)
                print("Download directory is writable")
            except Exception as e:
                print(f"Download directory issue: {e}")

            # Configure timeouts and waits
            self.driver.set_page_load_timeout(timeout)
            self.driver.implicitly_wait(10)
            self.wait = WebDriverWait(self.driver, timeout)

            # Maximize the browser window
            self.driver.maximize_window()

            # Note: CDP commands not available in Remote WebDriver
            # Download behavior is configured via Chrome preferences above
            logger.info("Download behavior configured via Chrome preferences")

            logger.info(
                "WebDriver created successfully with modern Selenium 4.x configuration"
            )
            return self.driver

        except Exception as e:
            logger.error(f"Failed to create WebDriver: {str(e)}")
            raise WebDriverException(f"Failed to create WebDriver: {str(e)}")

    def navigate_to_url(self, url: str) -> Dict[str, Any]:
        """
        Navigate to a specific URL.
        """
        try:
            if not self.driver:
                raise WebDriverException("Driver not initialized")

            logger.info(f"Navigating to: {url}")

            # Try multiple times with longer delays
            max_attempts = 3
            for attempt in range(max_attempts):
                try:
                    self.driver.get(url)

                    # Wait for page to load with explicit wait
                    self.wait.until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )
                    time.sleep(2)

                    return {
                        "success": True,
                        "current_url": self.driver.current_url,
                        "title": self.driver.title,
                    }

                except TimeoutException as e:
                    if attempt == max_attempts - 1:
                        raise
                    logger.warning(
                        f"Page load timeout on attempt {attempt + 1}, retrying..."
                    )
                    time.sleep(1)
                except Exception as e:
                    if attempt == max_attempts - 1:
                        raise
                    logger.warning(
                        f"Navigation error on attempt {attempt + 1}: {e}, retrying..."
                    )
                    time.sleep(1)

        except TimeoutException:
            return {"success": False, "error": "Page load timeout after all attempts"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def login_to_sellerise(self, credentials: Dict[str, str]) -> Dict[str, Any]:
        """
        Login to Sellerise.com with provided credentials.
        """
        try:
            if not self.driver:
                raise WebDriverException("Driver not initialized")

            # Navigate to login page
            login_url = "https://sellerise.com/signin"
            result = self.navigate_to_url(login_url)
            if not result["success"]:
                return result

            # login_modal_btn = self.driver.find_element(
            #     By.XPATH, "//a[contains(text(),'Login') and @data-type='sign-modal']"
            # )
            # login_modal_btn.click()

            # Wait for modal to fully load
            time.sleep(2)

            # Find and fill login form
            email_field = self.wait.until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            password_field = self.driver.find_element(By.NAME, "password")

            login_button = self.driver.find_element(By.XPATH, "//button[@id='smBth']")

            # Wait a bit more to ensure form is fully interactive
            time.sleep(1)

            # Fill credentials with delays
            email_field.clear()
            time.sleep(0.5)
            email_field.send_keys(credentials.get("email", ""))

            time.sleep(0.5)
            password_field.clear()
            time.sleep(0.5)
            password_field.send_keys(credentials.get("password", ""))

            # Submit form
            login_button.click()

            # Wait for user to solve captcha and login manually
            print(
                "🔐 Login form submitted. Please solve the captcha manually in VNC viewer..."
            )
            print("⏳ Waiting for successful login (checking for URL change)...")

            # Wait up to 5 minutes for login to complete
            max_wait_time = 300  # 5 minutes
            check_interval = 2  # Check every 2 seconds

            for i in range(0, max_wait_time, check_interval):
                try:
                    # Check if session is still alive first
                    if not self._is_session_alive():
                        print("❌ Browser window was closed manually!")
                        return {
                            "success": False,
                            "error": "Browser window closed during login process",
                            "current_url": None,
                        }

                    current_url = self.driver.current_url.lower()

                    # Check if we're no longer on login page
                    if "dashboard" in current_url:
                        print("✅ LOGIN SUCCESSFUL! User has been signed in.")
                        return {
                            "success": True,
                            "message": "Login successful - captcha solved manually",
                            "current_url": self.driver.current_url,
                        }

                    # Print progress every 30 seconds
                    if i % 30 == 0 and i > 0:
                        print(f"⏳ Still waiting for login... ({i}/{max_wait_time}s)")

                    time.sleep(check_interval)

                except Exception as e:
                    error_str = str(e).lower()
                    if any(
                        phrase in error_str
                        for phrase in [
                            "window already closed",
                            "no such window",
                            "chrome not reachable",
                            "invalid session",
                            "web view not found",
                        ]
                    ):
                        print("❌ Browser window was closed or session lost!")
                        return {
                            "success": False,
                            "error": "Browser window closed or session lost during login",
                            "current_url": None,
                        }
                    else:
                        print(f"⚠️ Error checking login status: {e}")
                        time.sleep(check_interval)

            # Timeout reached
            print("⏰ Timeout: Login was not completed within 5 minutes")
            return {
                "success": False,
                "error": "Login timeout - captcha not solved within 5 minutes",
                "current_url": self.driver.current_url,
            }

        except TimeoutException:
            return {"success": False, "error": "Login timeout - check credentials"}
        except Exception as e:
            return {"success": False, "error": f"Login failed: {str(e)}"}

    def _get_latest_download_folder(self, report_type: str) -> str:
        """
        Get the current monthly download folder (all report types in same folder).

        Args:
            report_type: Type of report (kept for compatibility, not used in folder structure)

        Returns:
            str: Path to the current monthly folder, None if not found
        """
        try:
            # Get current month in YYYY-MM format
            now = datetime.now()
            month_str = now.strftime("%Y-%m")

            possible_base_dirs = [
                "/app/downloads",
                "/home/seluser/downloads",
                "/tmp/downloads",
                os.path.expanduser("~/downloads"),
                "./downloads",
            ]

            for base_dir in possible_base_dirs:
                # Check for current month's folder: base_dir/YYYY-MM
                monthly_folder = os.path.join(base_dir, month_str)
                if os.path.exists(monthly_folder):
                    logger.info(
                        f"Found current monthly download folder: {monthly_folder}"
                    )
                    print(f"📁 Current monthly folder: {month_str}/ (all report types)")
                    return monthly_folder

            # If no existing folder found, return None so it gets created
            logger.info(
                f"No existing monthly folder found for {report_type} in {month_str}"
            )
            return None

        except Exception as e:
            logger.error(f"Error finding latest download folder: {str(e)}")
            return self.current_download_folder  # Fallback to current folder

    def _create_download_folder(self, report_type: str) -> str:
        """
        Create a monthly folder for downloads (all report types in same folder).

        Args:
            report_type: Type of report (kept for compatibility, not used in folder structure)

        Returns:
            str: Path to the created download folder
        """
        try:
            # Get current month in YYYY-MM format
            now = datetime.now()
            month_str = now.strftime("%Y-%m")

            # Create folder structure: /downloads/2025-08/ (all report types)
            # Try multiple possible base directories - prioritize host-accessible locations
            possible_base_dirs = [
                "/app/downloads",  # Should be accessible from host if volume mounted
                "/home/seluser/downloads",
                "/tmp/downloads",
                os.path.expanduser("~/downloads"),
                "./downloads",
            ]

            base_download_dir = None
            for base_dir in possible_base_dirs:
                try:
                    # Try to create the base directory if it doesn't exist
                    os.makedirs(base_dir, exist_ok=True)
                    # Test if we can write to it
                    test_file = os.path.join(base_dir, "test_write.tmp")
                    with open(test_file, "w") as f:
                        f.write("test")
                    os.remove(test_file)
                    base_download_dir = base_dir
                    break
                except Exception as e:
                    logger.debug(f"Cannot use {base_dir}: {e}")
                    continue

            if not base_download_dir:
                raise Exception("No writable download directory found")

            # Create monthly folder structure: downloads/2025-08/
            download_folder = os.path.join(base_download_dir, month_str)

            # Create the directory if it doesn't exist
            os.makedirs(download_folder, exist_ok=True)

            logger.info(f"Created monthly download folder: {download_folder}")
            print(f"📁 Created monthly download folder: {download_folder}")
            print(f"📅 Monthly structure: {month_str}/ (all report types)")
            print(
                f"🏠 Host accessible path: Use 'docker exec <container> ls -la {download_folder}' to verify"
            )
            print(f"📂 Base directory used: {base_download_dir}")

            # Check if this path might be accessible from host
            if base_download_dir == "/app/downloads":
                print(
                    "💡 Tip: Add 'volumes: - ./downloads:/app/downloads' to your docker-compose.yml to access from host"
                )
            elif base_download_dir.startswith("/tmp"):
                print(
                    "⚠️ Note: /tmp folders are not typically accessible from host - consider volume mounting"
                )

            # Store for later use
            self.current_download_folder = download_folder

            return download_folder

        except Exception as e:
            error_msg = f"Failed to create download folder: {str(e)}"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            # Fallback to default downloads folder
            fallback_folder = "/home/seluser/downloads"
            self.current_download_folder = fallback_folder
            return fallback_folder

    def _update_download_preferences(self, download_folder: str) -> None:
        """
        Update Chrome download preferences to use the specified folder.

        Args:
            download_folder: Path to the download folder
        """
        try:
            if self.driver:
                # Update download preferences using CDP (Chrome DevTools Protocol)
                # Note: This may not work in Remote WebDriver, but we'll try
                try:
                    self.driver.execute_cdp_cmd(
                        "Page.setDownloadBehavior",
                        {"behavior": "allow", "downloadPath": download_folder},
                    )
                    logger.info(f"Updated download path via CDP to: {download_folder}")
                    print(f"📂 Updated download path to: {download_folder}")
                except Exception as cdp_error:
                    logger.warning(
                        f"CDP command failed (expected in Remote WebDriver): {cdp_error}"
                    )
                    print(
                        f"⚠️ Could not update download path via CDP - using folder creation only"
                    )

        except Exception as e:
            logger.error(f"Failed to update download preferences: {str(e)}")
            print(f"❌ Failed to update download preferences: {str(e)}")

    def _authenticate_google_drive(self) -> bool:
        """
        Authenticate with Google Drive using service account.

        Returns:
            bool: True if authentication successful, False otherwise
        """
        if not self.google_drive_enabled:
            logger.debug("Google Drive integration not enabled")
            return False

        if self.drive_service:
            return True  # Already authenticated

        try:
            if not os.path.exists(self.google_drive_service_account_path):
                logger.error(
                    f"Service account file not found: {self.google_drive_service_account_path}"
                )
                return False

            # Define the scopes for Google Drive
            scopes = ["https://www.googleapis.com/auth/drive"]

            # Authenticate using service account
            credentials = service_account.Credentials.from_service_account_file(
                self.google_drive_service_account_path, scopes=scopes
            )

            # Build the Google Drive service
            self.drive_service = build("drive", "v3", credentials=credentials)

            logger.info("Successfully authenticated with Google Drive")
            print("🔐 Authenticated with Google Drive")
            return True

        except Exception as e:
            logger.error(f"Failed to authenticate with Google Drive: {str(e)}")
            print(f"❌ Google Drive authentication failed: {str(e)}")
            return False

    def _create_drive_folder(
        self, folder_name: str, parent_folder_id: str = None
    ) -> str:
        """
        Create a folder in Google Drive.

        Args:
            folder_name: Name of the folder to create
            parent_folder_id: ID of parent folder (optional)

        Returns:
            str: ID of the created folder, None if failed
        """
        if not self._authenticate_google_drive():
            return None

        try:
            folder_metadata = {
                "name": folder_name,
                "mimeType": "application/vnd.google-apps.folder",
            }

            if parent_folder_id:
                folder_metadata["parents"] = [parent_folder_id]
            elif self.google_drive_folder_id:
                folder_metadata["parents"] = [self.google_drive_folder_id]

            folder = (
                self.drive_service.files()
                .create(body=folder_metadata, fields="id", supportsAllDrives=True)
                .execute()
            )

            folder_id = folder.get("id")
            logger.info(f"Created Google Drive folder: {folder_name} (ID: {folder_id})")
            print(f"📁 Created Google Drive folder: {folder_name}")
            return folder_id

        except HttpError as e:
            logger.error(f"Failed to create Google Drive folder: {str(e)}")
            print(f"❌ Failed to create Google Drive folder: {str(e)}")
            return None

    def _upload_file_to_drive(
        self, file_path: str, drive_folder_id: str = None, custom_name: str = None
    ) -> str:
        """
        Upload a file to Google Drive.

        Args:
            file_path: Local path to the file to upload
            drive_folder_id: Google Drive folder ID to upload to
            custom_name: Custom name for the file (optional)

        Returns:
            str: ID of the uploaded file, None if failed
        """
        if not self._authenticate_google_drive():
            return None

        if not os.path.exists(file_path):
            logger.warning(f"File not found for upload: {file_path}")
            return None

        try:
            file_name = custom_name or os.path.basename(file_path)

            file_metadata = {"name": file_name}

            # Set parent folder
            if drive_folder_id:
                file_metadata["parents"] = [drive_folder_id]
            elif self.google_drive_folder_id:
                file_metadata["parents"] = [self.google_drive_folder_id]

            # Use resumable upload for files larger than 5MB
            file_size = os.path.getsize(file_path)
            if file_size > 5 * 1024 * 1024:  # 5MB
                media = MediaFileUpload(file_path, resumable=True)
            else:
                media = MediaFileUpload(file_path)

            request = self.drive_service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id,name,size",
                supportsAllDrives=True,
            )

            # Execute with timeout handling
            file = None
            if media.resumable():
                # Resumable upload with progress tracking
                response = None
                while response is None:
                    try:
                        status, response = request.next_chunk()
                        if status:
                            print(f"⬆️ Upload progress: {int(status.progress() * 100)}%")
                    except Exception as chunk_error:
                        logger.warning(
                            f"Upload chunk failed, retrying: {str(chunk_error)}"
                        )
                        import time

                        time.sleep(2)
                file = response
            else:
                # Regular upload
                file = request.execute()

            file_id = file.get("id")
            file_size = file.get("size", 0)

            logger.info(
                f"Uploaded file to Google Drive: {file_name} (ID: {file_id}, Size: {file_size} bytes)"
            )
            print(f"☁️ Uploaded to Google Drive: {file_name} ({file_size} bytes)")

            return file_id

        except HttpError as e:
            logger.error(f"Failed to upload file to Google Drive: {str(e)}")
            print(f"❌ Failed to upload to Google Drive: {str(e)}")
            return None

    def _upload_folder_to_drive(self, local_folder_path: str, report_type: str) -> str:
        """
        Upload an entire folder and its contents to Google Drive.

        Args:
            local_folder_path: Path to the local folder to upload
            report_type: Type of report for folder naming

        Returns:
            str: ID of the created Google Drive folder, None if failed
        """
        if not self._authenticate_google_drive():
            return None

        if not os.path.exists(local_folder_path):
            logger.warning(f"Folder not found for upload: {local_folder_path}")
            return None

        try:
            # Create folder structure in Google Drive
            folder_name = f"{report_type}_{os.path.basename(local_folder_path)}"
            drive_folder_id = self._create_drive_folder(folder_name)

            if not drive_folder_id:
                return None

            # Upload all files in the folder with progress tracking
            uploaded_files = []
            failed_files = []
            total_files = [
                f
                for f in os.listdir(local_folder_path)
                if os.path.isfile(os.path.join(local_folder_path, f))
            ]

            print(f"📤 Uploading {len(total_files)} files to Google Drive...")

            for i, filename in enumerate(total_files, 1):
                file_path = os.path.join(local_folder_path, filename)

                print(f"⬆️ Uploading file {i}/{len(total_files)}: {filename}")

                # Retry upload up to 3 times
                file_id = None
                for attempt in range(3):
                    file_id = self._upload_file_to_drive(file_path, drive_folder_id)
                    if file_id:
                        break
                    elif attempt < 2:
                        print(
                            f"⚠️ Upload failed, retrying {filename} (attempt {attempt + 2}/3)..."
                        )
                        import time

                        time.sleep(3)

                if file_id:
                    uploaded_files.append(filename)
                else:
                    failed_files.append(filename)
                    logger.error(f"Failed to upload file after 3 attempts: {filename}")

            if failed_files:
                print(
                    f"⚠️ {len(failed_files)} files failed to upload: {', '.join(failed_files)}"
                )

            logger.info(
                f"Uploaded folder to Google Drive: {folder_name} ({len(uploaded_files)} files)"
            )
            print(
                f"📂 Uploaded folder to Google Drive: {folder_name} ({len(uploaded_files)} files)"
            )

            return drive_folder_id

        except Exception as e:
            logger.error(f"Failed to upload folder to Google Drive: {str(e)}")
            print(f"❌ Failed to upload folder to Google Drive: {str(e)}")
            return None

    def _upload_monthly_folder_to_drive(self) -> Dict[str, Any]:
        """
        Upload the current monthly folder (2025-08) to Google Drive after exports are completed.
        
        Returns:
            dict: Result dictionary with success status and details
        """
        try:
            if not self._authenticate_google_drive():
                return {
                    "success": False,
                    "error": "Google Drive authentication failed",
                    "drive_folder_id": None
                }
            
            # Get current month folder
            from datetime import datetime
            current_month = datetime.now().strftime("%Y-%m")
            
            # Try to find the monthly folder in possible base directories
            possible_base_dirs = [
                "/app/downloads",
                "/home/seluser/downloads", 
                "/tmp/downloads",
                os.path.expanduser("~/downloads"),
                "./downloads",
            ]
            
            monthly_folder_path = None
            for base_dir in possible_base_dirs:
                potential_path = os.path.join(base_dir, current_month)
                if os.path.exists(potential_path) and os.path.isdir(potential_path):
                    monthly_folder_path = potential_path
                    break
            
            if not monthly_folder_path:
                return {
                    "success": False,
                    "error": f"Monthly folder {current_month} not found in any download directory",
                    "drive_folder_id": None
                }
            
            print(f"📤 Uploading monthly folder {current_month} to Google Drive...")
            print(f"📁 Source folder: {monthly_folder_path}")
            
            # Create the Drive folder with current month name
            drive_folder_id = self._create_drive_folder(current_month)
            
            if not drive_folder_id:
                return {
                    "success": False, 
                    "error": "Failed to create folder in Google Drive",
                    "drive_folder_id": None
                }
            
            # Get all files in the monthly folder
            files_to_upload = []
            for item in os.listdir(monthly_folder_path):
                item_path = os.path.join(monthly_folder_path, item)
                if os.path.isfile(item_path):
                    files_to_upload.append(item_path)
            
            if not files_to_upload:
                return {
                    "success": False,
                    "error": f"No files found in monthly folder {monthly_folder_path}",
                    "drive_folder_id": drive_folder_id
                }
            
            print(f"📤 Uploading {len(files_to_upload)} files from {current_month} folder...")
            
            # Upload all files with progress tracking
            uploaded_files = []
            failed_files = []
            
            for i, file_path in enumerate(files_to_upload, 1):
                filename = os.path.basename(file_path)
                print(f"⬆️ Uploading file {i}/{len(files_to_upload)}: {filename}")
                
                # Retry upload up to 3 times
                file_id = None
                for attempt in range(3):
                    file_id = self._upload_file_to_drive(file_path, drive_folder_id)
                    if file_id:
                        break
                    elif attempt < 2:
                        print(f"⚠️ Upload attempt {attempt + 1} failed for {filename}, retrying...")
                        time.sleep(2)
                
                if file_id:
                    uploaded_files.append({"filename": filename, "drive_file_id": file_id})
                    print(f"✅ Successfully uploaded: {filename}")
                else:
                    failed_files.append(filename)
                    print(f"❌ Failed to upload: {filename}")
            
            # Generate results
            success = len(uploaded_files) > 0
            message = f"Uploaded {len(uploaded_files)}/{len(files_to_upload)} files from {current_month} folder"
            
            if failed_files:
                message += f" (Failed: {len(failed_files)} files)"
            
            print(f"🎯 Google Drive upload completed: {message}")
            
            return {
                "success": success,
                "message": message,
                "drive_folder_id": drive_folder_id,
                "monthly_folder": current_month,
                "uploaded_files": uploaded_files,
                "failed_files": failed_files,
                "total_files": len(files_to_upload),
                "local_folder_path": monthly_folder_path
            }
            
        except Exception as e:
            error_msg = f"Failed to upload monthly folder to Google Drive: {str(e)}"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "drive_folder_id": None
            }

    def _move_downloaded_files(self, marketplace_name: str = None) -> None:
        """
        Move recently downloaded files from default download directory to the organized folder structure.

        Args:
            marketplace_name: Optional marketplace name to include in file naming
        """
        try:
            if not self.current_download_folder:
                logger.warning("No current download folder set, skipping file move")
                return

            # Try to find the Chrome download directory
            possible_source_dirs = [
                "/app/downloads",  # Should be accessible from host if volume mounted
                "/home/seluser/downloads",
                "/tmp/downloads",
                os.path.expanduser("~/downloads"),
                "./downloads",
            ]

            source_dir = None
            for dir_path in possible_source_dirs:
                if os.path.exists(dir_path) and os.path.isdir(dir_path):
                    source_dir = dir_path
                    break

            if not source_dir:
                logger.warning("Could not find Chrome download directory")
                print("⚠️ Could not find Chrome download directory to move files from")
                return

            target_dir = self.current_download_folder

            # Wait a moment for files to finish downloading
            time.sleep(2)

            # Get list of files in source download directory
            if os.path.exists(source_dir):
                files = os.listdir(source_dir)

                # Filter for recently created files (within last 30 seconds)
                recent_files = []
                current_time = time.time()

                for file in files:
                    file_path = os.path.join(source_dir, file)
                    if os.path.isfile(file_path):
                        # Check if file was created recently
                        file_time = os.path.getctime(file_path)
                        if current_time - file_time < 30:  # 30 seconds threshold
                            recent_files.append(file)

                if recent_files:
                    logger.info(
                        f"Found {len(recent_files)} recently downloaded files to move"
                    )
                    print(
                        f"📦 Moving {len(recent_files)} downloaded files to organized folder..."
                    )

                    for file in recent_files:
                        source_path = os.path.join(source_dir, file)

                        # Create a more descriptive filename if marketplace name is provided
                        if marketplace_name and marketplace_name != "Current":
                            name, ext = os.path.splitext(file)
                            new_filename = f"{marketplace_name}_{name}{ext}"
                        else:
                            new_filename = file

                        target_path = os.path.join(target_dir, new_filename)

                        try:
                            # Move the file
                            os.rename(source_path, target_path)
                            logger.info(f"Moved file: {file} -> {target_path}")
                            print(f"✅ Moved: {file} -> {new_filename}")
                        except Exception as move_error:
                            logger.error(f"Failed to move file {file}: {move_error}")
                            print(f"❌ Failed to move {file}: {move_error}")

                else:
                    print("📁 No recent files found to move")

                # Upload only the latest folder to Google Drive
                if hasattr(self, "_current_report_type"):
                    latest_folder = self._get_latest_download_folder(
                        self._current_report_type
                    )
                    if latest_folder:
                        print("☁️ Uploading latest folder to Google Drive...")
                        drive_folder_id = self._upload_folder_to_drive(
                            latest_folder, self._current_report_type
                        )

                        if drive_folder_id:
                            print(
                                f"✅ Successfully uploaded folder to Google Drive (ID: {drive_folder_id})"
                            )
                        else:
                            print(
                                "⚠️ Google Drive upload skipped (not configured or failed)"
                            )
                    else:
                        print("📁 No latest folder found for upload")

        except Exception as e:
            logger.error(f"Error moving downloaded files: {str(e)}")
            print(f"❌ Error moving downloaded files: {str(e)}")

            # Still attempt Google Drive upload even if file moving failed
            if hasattr(self, "_current_report_type"):
                latest_folder = self._get_latest_download_folder(
                    self._current_report_type
                )
                if latest_folder:
                    print(
                        "☁️ Attempting Google Drive upload despite file move errors..."
                    )
                    drive_folder_id = self._upload_folder_to_drive(
                        latest_folder, self._current_report_type
                    )

                    if drive_folder_id:
                        print(
                            f"✅ Successfully uploaded folder to Google Drive (ID: {drive_folder_id})"
                        )
                    else:
                        print("⚠️ Google Drive upload failed or not configured")
                else:
                    print("📁 No latest folder found for upload")

    def _is_session_alive(self) -> bool:
        """
        Check if the WebDriver session is still alive and the window is open.
        """
        try:
            if not self.driver:
                return False

            # Try to get current URL - this will fail if window is closed
            _ = self.driver.current_url

            # Try to get window handles - this will fail if all windows are closed
            handles = self.driver.window_handles
            if not handles:
                return False

            return True

        except Exception as e:
            # Common errors when session is dead:
            # - "no such window: target window already closed"
            # - "chrome not reachable"
            # - "invalid session id"
            error_str = str(e).lower()
            if any(
                phrase in error_str
                for phrase in [
                    "window already closed",
                    "no such window",
                    "chrome not reachable",
                    "invalid session",
                    "web view not found",
                ]
            ):
                return False
            # Re-raise other unexpected errors
            raise

    def _dismiss_modal_with_retry(self, max_attempts: int = 2) -> None:
        """
        Try to dismiss blocking modals with multiple common selectors.
        """
        modal_selectors = [
            "//button[contains(@class, 'close') or contains(@class, 'modal-close')]",
            "//div[@class='swal2-container']//button[@class='swal2-close']",
            "//div[contains(@class, 'modal')]//button[contains(@class, 'btn-close')]",
            "//button[contains(text(), '×') or contains(text(), 'Close')]",
        ]

        modal_found = False
        for attempt in range(max_attempts):
            try:
                # Check if any modals are present first
                for selector in modal_selectors:
                    try:
                        modal_elements = self.driver.find_elements(By.XPATH, selector)
                        for element in modal_elements:
                            if element.is_displayed():
                                print(f"🚫 Found blocking modal, dismissing...")
                                element.click()
                                time.sleep(0.5)  # Reduced delay
                                modal_found = True
                                return
                    except Exception:
                        continue

                # Only send ESC if we haven't found any modal elements
                if not modal_found and attempt == 0:
                    try:
                        self.driver.find_element(By.TAG_NAME, "body").send_keys(
                            Keys.ESCAPE
                        )
                        print("⌨️ Sent ESC key to dismiss modal")
                        time.sleep(0.5)  # Reduced delay
                    except Exception:
                        pass

                # If no modal found on first attempt, exit early
                if attempt == 0 and not modal_found:
                    print("✅ No blocking modals found")
                    return

            except Exception as e:
                logger.warning(f"Modal dismissal attempt {attempt + 1} failed: {e}")
                time.sleep(0.5)  # Reduced delay

        if not modal_found:
            print("✅ No blocking modals found")
        else:
            print("⚠️ Could not dismiss modal after all attempts")

    def _retry_with_stale_element_handling(
        self, action_func, element_description: str, max_attempts: int = 3
    ):
        """
        Retry an action that might encounter stale element references.
        """
        for attempt in range(max_attempts):
            try:
                print(
                    f"🔄 {element_description} (attempt {attempt + 1}/{max_attempts})"
                )
                result = action_func()
                print(f"✅ {element_description} successful")
                return result

            except StaleElementReferenceException:
                print(f"⚠️ Stale element reference, retrying {element_description}...")
                if attempt == max_attempts - 1:
                    raise
                time.sleep(1)
            except Exception as e:
                if attempt == max_attempts - 1:
                    raise
                print(f"⚠️ Error during {element_description}: {e}")
                time.sleep(1)

    def _wait_for_loading_overlay_to_disappear(self, max_wait: int = 1) -> None:
        """
        Wait for any loading overlays to disappear before interacting with elements.
        Optimized to check if overlays exist first before waiting.
        """
        loading_selectors = [
            "//div[contains(@class, 'main-content loading')]",
        ]

        # First, quickly check if any overlays are present
        overlays_found = []
        for selector in loading_selectors:
            try:
                elements = self.driver.find_elements(By.XPATH, selector)
                visible_elements = [e for e in elements if e.is_displayed()]
                if visible_elements:
                    overlays_found.append(selector)
            except Exception:
                continue

        if not overlays_found:
            return  # No overlays found, exit immediately

        print(
            f"⏳ Found {len(overlays_found)} loading overlays, waiting for them to disappear..."
        )

        # Only wait for the overlays that were actually found
        for selector in overlays_found:
            try:
                WebDriverWait(self.driver, max_wait).until_not(
                    EC.presence_of_element_located((By.XPATH, selector))
                )
                print(f"✅ Loading overlay disappeared: {selector}")
            except TimeoutException:
                print(f"⚠️ Overlay still present after {max_wait}s: {selector}")
            except Exception:
                continue

    def _click_with_intercept_handling(
        self, element_locator, element_description: str, max_attempts: int = 3
    ):
        """
        Click an element with handling for click interception and loading overlays.
        Optimized for faster execution.
        """
        # Try first click without overlay check for speed
        try:
            element = self.wait.until(EC.element_to_be_clickable(element_locator))
            element.click()
            print(f"✅ {element_description} successful")
            return element
        except ElementClickInterceptedException:
            # Only now check for overlays if click was intercepted
            pass
        except Exception as e:
            if max_attempts == 1:
                raise
            # Continue to retry logic for: {str(e)}

        # Retry with overlay handling
        for attempt in range(max_attempts):
            try:
                if attempt == 0:
                    print(f"🔄 {element_description} (handling overlays)")
                elif attempt > 0:
                    print(
                        f"🔄 {element_description} (attempt {attempt + 1}/{max_attempts})"
                    )

                # Check and wait for overlays only when needed
                self._wait_for_loading_overlay_to_disappear(max_wait=1)

                # Find and click the element
                element = self.wait.until(EC.element_to_be_clickable(element_locator))
                element.click()

                print(f"✅ {element_description} successful")
                return element

            except ElementClickInterceptedException as e:
                if "card-loader" in str(e):
                    time.sleep(1)  # Reduced wait time for card loader
                self._wait_for_loading_overlay_to_disappear(max_wait=3)
                if attempt == max_attempts - 1:
                    raise
                time.sleep(1)  # Reduced retry delay

            except (StaleElementReferenceException, TimeoutException):
                if attempt == max_attempts - 1:
                    raise
                time.sleep(1)  # Reduced retry delay

            except Exception as e:
                if attempt == max_attempts - 1:
                    raise
                logger.debug(f"Retry attempt {attempt + 1} failed: {str(e)}")
                time.sleep(1)  # Reduced retry delay

    def navigate_to_export(
        self, report_type=None, single_marketplace_only: bool = False
    ) -> Dict[str, Any]:
        """
        Navigate to specified report page, cycle through all marketplaces and export data for each.

        Args:
            report_type: Type of report to export. Options:
                - "extended_info": https://sellerise.com/sales-profit?section=extendedInfoTable
                - "product_summary": https://sellerise.com/sales-profit?section=productSummaryTable
                - "pnl": https://sellerise.com/pnl
                - "payouts": https://sellerise.com/payouts
                - None: Export all four report types
            single_marketplace_only: If True, only process the first marketplace
        """
        time.sleep(1)
        try:
            if not self.driver:
                raise WebDriverException("Driver not initialized")

            # If report_type is None, loop through all four report types
            if report_type is None:
                print(
                    "🔄 Running all report types: extended_info, product_summary, pnl, payouts"
                )
                all_report_types = [
                    "extended_info",
                    "product_summary",
                    "pnl",
                    "payouts",
                ]
                all_results = []

                for current_report_type in all_report_types:
                    print(f"\n📊 Processing report type: {current_report_type}")

                    # Create download folder for this report type
                    download_folder = self._create_download_folder(current_report_type)
                    self._update_download_preferences(download_folder)

                    # Route to specific export function
                    if current_report_type == "extended_info":
                        result = self._export_extended_info_table(
                            single_marketplace_only
                        )
                    elif current_report_type == "product_summary":
                        result = self._export_product_summary_table(
                            single_marketplace_only
                        )
                    elif current_report_type == "pnl":
                        result = self._export_pnl_report(single_marketplace_only)
                    elif current_report_type == "payouts":
                        result = self._export_payouts_report(single_marketplace_only)

                    result["report_type"] = current_report_type
                    all_results.append(result)

                    if result["success"]:
                        print(f"✅ {current_report_type} export completed successfully")
                    else:
                        print(
                            f"❌ {current_report_type} export failed: {result.get('error', 'Unknown error')}"
                        )

                # Return summary of all report exports
                successful_reports = [r for r in all_results if r["success"]]
                failed_reports = [r for r in all_results if not r["success"]]
                
                # Upload monthly folder to Google Drive after all exports
                print("\n📤 Starting Google Drive upload of monthly folder...")
                drive_upload_result = self._upload_monthly_folder_to_drive()

                return {
                    "success": len(successful_reports) > 0,
                    "message": f"Completed {len(successful_reports)}/{len(all_report_types)} report types successfully",
                    "successful_reports": successful_reports,
                    "failed_reports": failed_reports,
                    "total_report_types": len(all_report_types),
                    "all_results": all_results,
                    "google_drive_upload": drive_upload_result,
                }

            # Single report type mode
            # Create download folder for this report type
            download_folder = self._create_download_folder(report_type)
            self._update_download_preferences(download_folder)

            # Route to specific export function based on report type
            export_result = None
            if report_type == "extended_info":
                export_result = self._export_extended_info_table(single_marketplace_only)
            elif report_type == "product_summary":
                export_result = self._export_product_summary_table(single_marketplace_only)
            elif report_type == "pnl":
                export_result = self._export_pnl_report(single_marketplace_only)
            elif report_type == "payouts":
                export_result = self._export_payouts_report(single_marketplace_only)
            else:
                return {
                    "success": False,
                    "error": f"Unknown report type: {report_type}",
                }
            
            # Upload monthly folder to Google Drive after single report export
            print("\n📤 Starting Google Drive upload of monthly folder...")
            drive_upload_result = self._upload_monthly_folder_to_drive()
            
            # Add Google Drive upload result to export result
            if export_result:
                export_result["google_drive_upload"] = drive_upload_result
            
            return export_result

        except Exception as e:
            error_msg = f"Export navigation failed: {str(e)}"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {"success": False, "error": error_msg}

    def _export_extended_info_table(
        self, single_marketplace_only: bool = False
    ) -> Dict[str, Any]:
        """
        Export extended info table report - this is the current working implementation.
        URL: https://sellerise.com/sales-profit?section=extendedInfoTable
        """
        sales_profit_url = (
            "https://sellerise.com/sales-profit?section=extendedInfoTable"
        )

        print("📊 Navigating to extended info table...")
        logger.info(f"Navigating to: {sales_profit_url}")
        self.driver.get(sales_profit_url)

        # Wait for page to load
        self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        print("✅ Extended info table page loaded successfully")

        # Handle modal dismissal with retry logic
        self._dismiss_modal_with_retry()
        time.sleep(1)

        # Get all available marketplaces
        print("🔍 Getting all available marketplaces...")
        all_marketplaces = self._get_all_marketplaces()
        export_results = []

        if not all_marketplaces:
            print("📍 No marketplaces found, exporting current marketplace only")
            all_marketplaces = [{"name": "Current", "index": 0}]

        # Cycle through each marketplace
        for i, marketplace in enumerate(all_marketplaces):
            marketplace_name = marketplace.get("name", f"Marketplace {i+1}")
            if not marketplace_name:
                continue
            print(
                f"\n🏪 Processing marketplace {i+1}/{len(all_marketplaces)}: {marketplace_name}"
            )

            # Additional bug fix: If this is the first iteration (i == 0), click the second marketplace first
            # then go back to the first one to avoid Canada to USA bug (double protection with _switch_to_marketplace)
            if i == 0 and len(all_marketplaces) > 1:
                print("🐛 Export method bug fix: Clicking second marketplace first...")
                temp_switch_result = self._switch_to_marketplace(all_marketplaces[1]["index"])
                if temp_switch_result["success"]:
                    time.sleep(2)
                    print("🔄 Now switching back to first marketplace...")
                else:
                    print("⚠️ Temporary switch to second marketplace failed, proceeding normally...")

            # Switch to the target marketplace (bug fix also handled in _switch_to_marketplace method)
            switch_result = self._switch_to_marketplace(marketplace["index"])
            if not switch_result["success"]:
                print(
                    f"⚠️ Failed to switch to marketplace {marketplace_name}, skipping..."
                )
                continue

            # Wait for page to reload after marketplace switch
            time.sleep(3)
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            # Export data for current marketplace
            export_button_xpath = "(//button[contains(text(),'Export') and @data-original-title='Export with the current configurations.' ])[1]"
            export_result = self._export_current_marketplace_data(
                marketplace_name, export_button_xpath, "extended_info"
            )
            export_results.append(export_result)

            if not export_result["success"]:
                print(f"❌ Export failed for marketplace {marketplace_name}")
            else:
                print(f"✅ Export successful for marketplace {marketplace_name}")

            # Break after first marketplace if single_marketplace_only is enabled
            if single_marketplace_only:
                print("🏪 Single marketplace mode: stopping after first marketplace")
                break

        # Return summary of all exports
        successful_exports = [r for r in export_results if r["success"]]
        failed_exports = [r for r in export_results if not r["success"]]

        return {
            "success": len(successful_exports) > 0,
            "message": f"Completed extended info exports for {len(successful_exports)}/{len(all_marketplaces)} marketplaces",
            "successful_exports": successful_exports,
            "failed_exports": failed_exports,
            "total_marketplaces": len(all_marketplaces),
        }

    def _export_product_summary_table(
        self, single_marketplace_only: bool = False
    ) -> Dict[str, Any]:
        """
        Export product summary table report.
        URL: https://sellerise.com/sales-profit?section=productSummaryTable
        """
        sales_profit_url = (
            "https://sellerise.com/sales-profit?section=productSummaryTable"
        )

        print("📊 Navigating to product summary table...")
        logger.info(f"Navigating to: {sales_profit_url}")
        self.driver.get(sales_profit_url)

        # Wait for page to load
        self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        print("✅ Product summary table page loaded successfully")

        # Handle modal dismissal with retry logic
        self._dismiss_modal_with_retry()
        time.sleep(1)

        # Get all available marketplaces
        print("🔍 Getting all available marketplaces...")
        all_marketplaces = self._get_all_marketplaces()
        export_results = []

        if not all_marketplaces:
            print("📍 No marketplaces found, exporting current marketplace only")
            all_marketplaces = [{"name": "Current", "index": 0}]

        # Cycle through each marketplace
        for i, marketplace in enumerate(all_marketplaces):
            marketplace_name = marketplace.get("name", f"Marketplace {i+1}")
            if not marketplace_name:
                continue
            print(
                f"\n🏪 Processing marketplace {i+1}/{len(all_marketplaces)}: {marketplace_name}"
            )

            # Additional bug fix: If this is the first iteration (i == 0), click the second marketplace first
            # then go back to the first one to avoid Canada to USA bug (double protection with _switch_to_marketplace)
            if i == 0 and len(all_marketplaces) > 1:
                print("🐛 Export method bug fix: Clicking second marketplace first...")
                temp_switch_result = self._switch_to_marketplace(all_marketplaces[1]["index"])
                if temp_switch_result["success"]:
                    time.sleep(2)
                    print("🔄 Now switching back to first marketplace...")
                else:
                    print("⚠️ Temporary switch to second marketplace failed, proceeding normally...")

            # Switch to the target marketplace (bug fix also handled in _switch_to_marketplace method)
            switch_result = self._switch_to_marketplace(marketplace["index"])
            if not switch_result["success"]:
                print(
                    f"⚠️ Failed to switch to marketplace {marketplace_name}, skipping..."
                )
                continue

            # Wait for page to reload after marketplace switch
            time.sleep(3)
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            # Export data for current marketplace with product_summary report type
            export_result = self._export_current_marketplace_data(
                marketplace_name, report_type="product_summary"
            )
            export_results.append(export_result)

            if not export_result["success"]:
                print(f"❌ Export failed for marketplace {marketplace_name}")
            else:
                print(f"✅ Export successful for marketplace {marketplace_name}")

            # Break after first marketplace if single_marketplace_only is enabled
            if single_marketplace_only:
                print("🏪 Single marketplace mode: stopping after first marketplace")
                break

        # Return summary of all exports
        successful_exports = [r for r in export_results if r["success"]]
        failed_exports = [r for r in export_results if not r["success"]]

        return {
            "success": len(successful_exports) > 0,
            "message": f"Completed product summary exports for {len(successful_exports)}/{len(all_marketplaces)} marketplaces",
            "successful_exports": successful_exports,
            "failed_exports": failed_exports,
            "total_marketplaces": len(all_marketplaces),
        }

    def _export_pnl_report(
        self, single_marketplace_only: bool = False
    ) -> Dict[str, Any]:
        """
        Export P&L report.
        URL: https://sellerise.com/pnl
        """
        pnl_url = "https://sellerise.com/pnl"

        print("📊 Navigating to P&L report...")
        logger.info(f"Navigating to: {pnl_url}")
        self.driver.get(pnl_url)

        # Wait for page to load
        self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        print("✅ P&L report page loaded successfully")

        # Handle modal dismissal with retry logic
        self._dismiss_modal_with_retry()
        time.sleep(1)

        # Get all available marketplaces
        print("🔍 Getting all available marketplaces...")
        all_marketplaces = self._get_all_marketplaces()
        export_results = []

        if not all_marketplaces:
            print("📍 No marketplaces found, exporting current marketplace only")
            all_marketplaces = [{"name": "Current", "index": 0}]

        # Cycle through each marketplace
        for i, marketplace in enumerate(all_marketplaces):
            marketplace_name = marketplace.get("name", f"Marketplace {i+1}")
            if not marketplace_name:
                continue
            print(
                f"\n🏪 Processing marketplace {i+1}/{len(all_marketplaces)}: {marketplace_name}"
            )

            # Additional bug fix: If this is the first iteration (i == 0), click the second marketplace first
            # then go back to the first one to avoid Canada to USA bug (double protection with _switch_to_marketplace)
            if i == 0 and len(all_marketplaces) > 1:
                print("🐛 Export method bug fix: Clicking second marketplace first...")
                temp_switch_result = self._switch_to_marketplace(all_marketplaces[1]["index"])
                if temp_switch_result["success"]:
                    time.sleep(2)
                    print("🔄 Now switching back to first marketplace...")
                else:
                    print("⚠️ Temporary switch to second marketplace failed, proceeding normally...")

            # Switch to the target marketplace (bug fix also handled in _switch_to_marketplace method)
            switch_result = self._switch_to_marketplace(marketplace["index"])
            if not switch_result["success"]:
                print(
                    f"⚠️ Failed to switch to marketplace {marketplace_name}, skipping..."
                )
                continue

            # Wait for page to reload after marketplace switch
            time.sleep(3)
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            # Export data for current marketplace - P&L may have different export flow
            export_result = self._export_current_marketplace_data(
                marketplace_name, report_type="pnl"
            )
            export_results.append(export_result)

            if not export_result["success"]:
                print(f"❌ Export failed for marketplace {marketplace_name}")
            else:
                print(f"✅ Export successful for marketplace {marketplace_name}")

            # Break after first marketplace if single_marketplace_only is enabled
            if single_marketplace_only:
                print("🏪 Single marketplace mode: stopping after first marketplace")
                break

        # Return summary of all exports
        successful_exports = [r for r in export_results if r["success"]]
        failed_exports = [r for r in export_results if not r["success"]]

        return {
            "success": len(successful_exports) > 0,
            "message": f"Completed P&L exports for {len(successful_exports)}/{len(all_marketplaces)} marketplaces",
            "successful_exports": successful_exports,
            "failed_exports": failed_exports,
            "total_marketplaces": len(all_marketplaces),
        }

    def _export_payouts_report(
        self, single_marketplace_only: bool = False
    ) -> Dict[str, Any]:
        """
        Export payouts report.
        URL: https://sellerise.com/payouts

        Args:
            single_marketplace_only: If True, only export from the first marketplace
        """
        payouts_url = "https://sellerise.com/payouts"

        print("📊 Navigating to payouts report...")
        logger.info(f"Navigating to: {payouts_url}")
        self.driver.get(payouts_url)

        # Wait for page to load
        self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        print("✅ Payouts report page loaded successfully")

        # Handle modal dismissal with retry logic
        self._dismiss_modal_with_retry()
        time.sleep(1)

        # Get all available marketplaces
        print("🔍 Getting all available marketplaces...")
        all_marketplaces = self._get_all_marketplaces()
        export_results = []

        if not all_marketplaces:
            print("📍 No marketplaces found, exporting current marketplace only")
            all_marketplaces = [{"name": "Current", "index": 0}]

        # Limit to first marketplace for testing if requested
        if single_marketplace_only:
            all_marketplaces = all_marketplaces[:1]  # Only take the first marketplace
            print(
                f"🧪 TESTING MODE: Limited to first marketplace only ({all_marketplaces[0]['name']})"
            )

        # Cycle through each marketplace
        for i, marketplace in enumerate(all_marketplaces):
            marketplace_name = marketplace.get("name", f"Marketplace {i+1}")
            if not marketplace_name:
                continue
            print(
                f"\n🏪 Processing marketplace {i+1}/{len(all_marketplaces)}: {marketplace_name}"
            )

            # Additional bug fix for payouts: If this is the first iteration (i == 0), click the second marketplace first
            # then go back to the first one to avoid Canada to USA bug (double protection with _switch_to_marketplace)
            if i == 0 and len(all_marketplaces) > 1:
                print("🐛 Payouts method bug fix: Clicking second marketplace first...")
                temp_switch_result = self._switch_to_marketplace(all_marketplaces[1]["index"])
                if temp_switch_result["success"]:
                    time.sleep(2)
                    print("🔄 Now switching back to first marketplace...")
                else:
                    print("⚠️ Temporary switch to second marketplace failed, proceeding normally...")

            # Switch to the target marketplace (bug fix also handled in _switch_to_marketplace method)
            switch_result = self._switch_to_marketplace(marketplace["index"])
            if not switch_result["success"]:
                print(
                    f"⚠️ Failed to switch to marketplace {marketplace_name}, skipping..."
                )
                continue

            # Wait for page to reload after marketplace switch
            time.sleep(3)
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            # Export data for current marketplace - Payouts may have different export flow
            export_result = self._export_payouts_marketplace_data(marketplace_name)
            export_results.append(export_result)

            if not export_result["success"]:
                print(f"❌ Export failed for marketplace {marketplace_name}")
            else:
                print(f"✅ Export successful for marketplace {marketplace_name}")

            # Break after first marketplace if single_marketplace_only is enabled (redundant but safe)
            if single_marketplace_only:
                print("🏪 Single marketplace mode: stopping after first marketplace")
                break

        # Return summary of all exports
        successful_exports = [r for r in export_results if r["success"]]
        failed_exports = [r for r in export_results if not r["success"]]

        return {
            "success": len(successful_exports) > 0,
            "message": f"Completed payouts exports for {len(successful_exports)}/{len(all_marketplaces)} marketplaces",
            "successful_exports": successful_exports,
            "failed_exports": failed_exports,
            "total_marketplaces": len(all_marketplaces),
        }

    def _get_all_marketplaces(self) -> List[Dict[str, Any]]:
        """Get list of all available marketplaces"""
        try:
            # Open marketplaces menu
            marketplaces_menu = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//div[@id='marketplaces-menu']"))
            )
            time.sleep(4)
            marketplaces_menu.click()
            time.sleep(4)  # Ensure longer wait time to avoid missing marketplace

            # Scroll to bottom of dropdown to load all hidden marketplaces
            try:
                print("📜 Scrolling dropdown to load all marketplaces...")

                # Try multiple strategies to find and scroll the dropdown container
                dropdown_container = None
                scroll_selectors = [
                    "//div[@id='marketplaces-scroll-wrapper']",
                    "//div[@id='marketplaces-menu']//div[contains(@class,'dropdown-menu')]",
                    "//div[@id='marketplaces-menu']//div[contains(@class,'scroll')]",
                    "//div[@id='marketplaces-menu']//div[contains(@class,'dropdown')]",
                    "//div[@id='marketplaces-menu']//div[@class='dropdown-menu']",
                    "//div[@id='marketplaces-menu']//ul",
                    "//div[@id='marketplaces-menu']",  # Last resort: the menu itself
                ]

                for selector in scroll_selectors:
                    try:
                        container = self.driver.find_element(By.XPATH, selector)
                        if container:
                            # Check if this element is scrollable
                            scroll_height = self.driver.execute_script(
                                "return arguments[0].scrollHeight;", container
                            )
                            client_height = self.driver.execute_script(
                                "return arguments[0].clientHeight;", container
                            )

                            print(f"🔍 Trying selector: {selector}")
                            print(
                                f"   ScrollHeight: {scroll_height}, ClientHeight: {client_height}"
                            )

                            if scroll_height > client_height:
                                dropdown_container = container
                                print(
                                    f"✅ Found scrollable container with selector: {selector}"
                                )
                                break
                            else:
                                print(f"   Not scrollable (heights equal)")

                    except Exception as e:
                        print(f"   Selector failed: {str(e)[:50]}")
                        continue

                if dropdown_container:
                    # Get initial scroll info
                    initial_scroll = self.driver.execute_script(
                        "return arguments[0].scrollTop;", dropdown_container
                    )
                    scroll_height = self.driver.execute_script(
                        "return arguments[0].scrollHeight;", dropdown_container
                    )
                    client_height = self.driver.execute_script(
                        "return arguments[0].clientHeight;", dropdown_container
                    )

                    print(
                        f"📊 Initial scroll: {initial_scroll}, ScrollHeight: {scroll_height}, ClientHeight: {client_height}"
                    )

                    # Scroll to the bottom immediately
                    self.driver.execute_script(
                        "arguments[0].scrollTop = arguments[0].scrollHeight;",
                        dropdown_container,
                    )
                    time.sleep(2)  # Wait for lazy-loaded content

                    # Check if we actually scrolled
                    final_scroll = self.driver.execute_script(
                        "return arguments[0].scrollTop;", dropdown_container
                    )
                    print(f"📊 After scroll: {final_scroll}")

                    # Progressive scrolling for lazy loading
                    max_scroll = scroll_height - client_height
                    if max_scroll > 0:
                        step_size = max_scroll // 5
                        current_scroll = 0

                        for step_num in range(
                            6
                        ):  # 6 steps to ensure we reach the bottom
                            target_scroll = min(current_scroll + step_size, max_scroll)
                            self.driver.execute_script(
                                f"arguments[0].scrollTop = {target_scroll};",
                                dropdown_container,
                            )
                            print(
                                f"   Step {step_num + 1}: scrolled to {target_scroll}"
                            )
                            time.sleep(0.8)  # Longer delay for lazy loading
                            current_scroll = target_scroll

                        # Final scroll to absolute bottom
                        self.driver.execute_script(
                            "arguments[0].scrollTop = arguments[0].scrollHeight;",
                            dropdown_container,
                        )
                        time.sleep(1)

                    # Scroll back to original position
                    print(f"📊 Scrolling back to original position: {initial_scroll}")
                    self.driver.execute_script(
                        f"arguments[0].scrollTop = {initial_scroll};",
                        dropdown_container,
                    )
                    time.sleep(1)  # Wait for scroll to complete

                    print(
                        "✅ Finished scrolling dropdown and returned to original position"
                    )
                else:
                    print("⚠️ No scrollable dropdown container found")

            except Exception as scroll_error:
                print(f"⚠️ Dropdown scrolling failed: {scroll_error}")

                # Fallback: try different scrolling approaches
                try:
                    print("🔄 Trying fallback scrolling methods...")

                    # Method 1: Scroll the marketplaces menu itself
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'end'});",
                        marketplaces_menu,
                    )
                    time.sleep(1)

                    # Method 2: Try to scroll the entire page down
                    self.driver.execute_script("window.scrollBy(0, 500);")
                    time.sleep(1)

                    # Method 3: Use keyboard to scroll down in the dropdown
                    from selenium.webdriver.common.keys import Keys

                    marketplaces_menu.send_keys(Keys.END)
                    time.sleep(1)

                    print("✅ Fallback scrolling completed")

                except Exception as fallback_error:
                    print(f"⚠️ All scrolling methods failed: {fallback_error}")
                    print("ℹ️ Proceeding without scrolling - may miss some marketplaces")

            # Get all marketplace options
            marketplace_elements = self.driver.find_elements(
                By.XPATH,
                "//div[@id='marketplaces-menu']//div[contains(@class,'marketplaces-menu__link')]",
            )
            print("LENGTH", len(marketplace_elements))

            marketplaces = []
            for i, element in enumerate(marketplace_elements):
                try:
                    # Get marketplace name from span element
                    name_element = element.find_element(
                        By.XPATH, ".//span[contains(@class,'d-inline-block')]"
                    )
                    marketplace_name = name_element.text.strip()
                    if not marketplace_name:
                        # Don't include marketplace without name, but log it
                        print(f"⚠️ Skipping marketplace at index {i}: no name found")
                        continue
                    if "Unknown" in marketplace_name:
                        # Don't include unknown marketplaces
                        print(
                            f"⚠️ Skipping unknown marketplace at index {i}: {marketplace_name}"
                        )
                        continue
                    marketplaces.append(
                        {"name": marketplace_name, "index": i, "element": element}
                    )
                    print(
                        f"✅ Found marketplace {len(marketplaces)}: {marketplace_name} (DOM index: {i})"
                    )
                except Exception as e:
                    # Log the exception but don't add unknown marketplaces
                    print(
                        f"⚠️ Skipping marketplace at index {i}: failed to get name - {e}"
                    )
                    continue

            # Close menu
            self.driver.find_element(By.TAG_NAME, "body").click()
            return marketplaces

        except Exception as e:
            print(f"⚠️ Error getting marketplace list: {e}")
            return []

    def _wait_for_success_modal_to_disappear(self, max_wait: int = 10) -> None:
        """
        Check for and click 'Report was successfully generated' modal to dismiss it.

        Args:
            max_wait: Maximum time to wait for modal to disappear (seconds)
        """
        try:
            # Look for modal with "Report was successfully generated" text
            success_modal_xpath = (
                "//span[contains(text(), 'Report was successfully generated')]"
            )

            # First check if the modal exists
            modal_elements = self.driver.find_elements(By.XPATH, success_modal_xpath)

            if modal_elements:
                # Check if any of the found elements are visible
                visible_modal = None
                for modal in modal_elements:
                    if modal.is_displayed():
                        visible_modal = modal
                        break

                if visible_modal:
                    print(
                        "🔔 Found 'Report was successfully generated' modal, clicking to dismiss..."
                    )

                    # Try to dismiss the modal immediately by clicking close button
                    try:
                        close_button = self.driver.find_element(
                            By.XPATH,
                            "//button[@data-notify='dismiss']",
                        )

                        if close_button:
                            close_button.click()
                            print("🔴 Clicked modal close button")

                        else:
                            # Try clicking on the modal backdrop or press ESC
                            print("🔍 No close button found, trying ESC key...")
                            self.driver.find_element(By.TAG_NAME, "body").send_keys(
                                Keys.ESCAPE
                            )
                            print("⌨️ Sent ESC key to dismiss modal")

                    except Exception as dismiss_e:
                        print(f"⚠️ Could not dismiss success modal: {dismiss_e}")

                    # Brief wait to confirm modal is gone
                    time.sleep(1)

                    # Check if modal is still there
                    remaining_modals = self.driver.find_elements(
                        By.XPATH, success_modal_xpath
                    )
                    visible_remaining = any(m.is_displayed() for m in remaining_modals)

                    if visible_remaining:
                        print(
                            "⚠️ Modal still visible, waiting for it to disappear naturally..."
                        )
                        try:
                            WebDriverWait(self.driver, max_wait).until_not(
                                EC.visibility_of_element_located(
                                    (By.XPATH, success_modal_xpath)
                                )
                            )
                            print("✅ Success modal finally disappeared")
                        except TimeoutException:
                            print(
                                f"⚠️ Modal still visible after {max_wait} seconds, proceeding anyway"
                            )
                    else:
                        print("✅ Success modal dismissed successfully")
                else:
                    print("✅ Success modal found but not visible")
            else:
                print("✅ No success modal found")

        except Exception as e:
            print(f"⚠️ Error checking for success modal: {e}")

    def _switch_to_marketplace(self, marketplace_index: int) -> Dict[str, Any]:
        """Switch to a specific marketplace by index"""
        try:
            # Check for and wait for "Report was successfully generated" modal to disappear
            self._wait_for_success_modal_to_disappear()

            # Open marketplaces menu
            marketplaces_menu = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//div[@id='marketplaces-menu']"))
            )
            marketplaces_menu.click()
            time.sleep(2)

            # First check how many marketplace elements are initially visible
            initial_marketplace_elements = self.driver.find_elements(
                By.XPATH,
                "//div[@id='marketplaces-menu']//div[contains(@class,'marketplaces-menu__link')]",
            )
            print(
                f"📊 Switch function found {len(initial_marketplace_elements)} marketplace elements initially"
            )

            # Only scroll if we need to access a marketplace beyond what's initially visible
            # OR if we have many marketplaces (19+) that might require scrolling to load all
            needs_scrolling = marketplace_index >= 19

            if needs_scrolling:
                print("📜 Scrolling needed - loading all marketplaces...")
                try:
                    # Try multiple strategies to find and scroll the dropdown container
                    dropdown_container = None
                    scroll_selectors = [
                        "//div[@id='marketplaces-scroll-wrapper']",
                        "//div[@id='marketplaces-menu']//div[contains(@class,'dropdown-menu')]",
                        "//div[@id='marketplaces-menu']//div[contains(@class,'scroll')]",
                        "//div[@id='marketplaces-menu']//div[contains(@class,'dropdown')]",
                        "//div[@id='marketplaces-menu']//div[@class='dropdown-menu']",
                        "//div[@id='marketplaces-menu']//ul",
                        "//div[@id='marketplaces-menu']",  # Last resort: the menu itself
                    ]

                    for selector in scroll_selectors:
                        try:
                            container = self.driver.find_element(By.XPATH, selector)
                            if container:
                                scroll_height = self.driver.execute_script(
                                    "return arguments[0].scrollHeight;", container
                                )
                                client_height = self.driver.execute_script(
                                    "return arguments[0].clientHeight;", container
                                )

                                if scroll_height > client_height:
                                    dropdown_container = container
                                    print(
                                        f"✅ Switch function found scrollable container: {selector}"
                                    )
                                    break

                        except Exception:
                            continue

                    if dropdown_container:
                        # Progressive scrolling to load all marketplaces
                        self.driver.execute_script(
                            "arguments[0].scrollTop = arguments[0].scrollHeight;",
                            dropdown_container,
                        )
                        time.sleep(2)

                        # Get scroll dimensions for progressive scrolling
                        scroll_height = self.driver.execute_script(
                            "return arguments[0].scrollHeight;", dropdown_container
                        )
                        client_height = self.driver.execute_script(
                            "return arguments[0].clientHeight;", dropdown_container
                        )
                        max_scroll = scroll_height - client_height

                        if max_scroll > 0:
                            step_size = max_scroll // 5
                            current_scroll = 0

                            for _ in range(6):
                                target_scroll = min(
                                    current_scroll + step_size, max_scroll
                                )
                                self.driver.execute_script(
                                    f"arguments[0].scrollTop = {target_scroll};",
                                    dropdown_container,
                                )
                                time.sleep(0.8)
                                current_scroll = target_scroll

                            # Final scroll to absolute bottom
                            self.driver.execute_script(
                                "arguments[0].scrollTop = arguments[0].scrollHeight;",
                                dropdown_container,
                            )
                            time.sleep(1)

                        print("✅ Switch function finished scrolling dropdown")
                    else:
                        print(
                            "⚠️ Switch function: No scrollable container found, trying fallback..."
                        )
                        # Fallback scrolling methods
                        try:
                            from selenium.webdriver.common.keys import Keys

                            marketplaces_menu.send_keys(Keys.END)
                            time.sleep(1)
                            self.driver.execute_script("window.scrollBy(0, 300);")
                            time.sleep(1)
                        except Exception:
                            pass

                except Exception as scroll_error:
                    print(f"⚠️ Switch function scrolling failed: {scroll_error}")
            else:
                print("✅ No scrolling needed - target marketplace is already visible")

            # Get marketplace elements after optional scrolling
            marketplace_elements = self.driver.find_elements(
                By.XPATH,
                "//div[@id='marketplaces-menu']//div[contains(@class,'marketplaces-menu__link')]",
            )
            print(
                f"📊 Switch function found {len(marketplace_elements)} marketplace elements after processing"
            )

            if marketplace_index < len(marketplace_elements):
                # Bug fix for index 0: Click index 1 first, then USA element, then go back to index 0
                if marketplace_index == 0 and len(marketplace_elements) > 1:
                    print(
                        "🐛 Index 0 bug fix: Clicking index 1 first to avoid Canada selection..."
                    )
                    try:
                        # Click index 1 temporarily
                        temp_element = marketplace_elements[1]
                        self.driver.execute_script(
                            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                            temp_element,
                        )
                        time.sleep(0.5)
                        temp_clickable = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable(temp_element)
                        )
                        temp_clickable.click()
                        print("🔄 Temporary click on index 1 successful")
                        time.sleep(2)

                        # Now look for and click USA element
                        try:
                            usa_element = temp_element.find_element(
                                By.XPATH, ".//h4[contains(text(),'USA')]"
                            )
                            if usa_element and usa_element.is_displayed():
                                usa_element.click()
                                print("🇺🇸 Clicked USA element on index 1")
                                time.sleep(1)
                            else:
                                print(
                                    "⚠️ USA element not found on index 1, continuing normally"
                                )
                        except Exception as usa_e:
                            print(f"⚠️ Could not click USA element on index 1: {usa_e}")

                        print("🔄 Now proceeding to click index 0...")
                        
                        # Re-open marketplace menu since it might have closed after USA click
                        try:
                            print("🔄 Re-opening marketplace menu after temporary click...")
                            time.sleep(1)  # Small delay to let previous action settle
                            marketplaces_menu = self.wait.until(
                                EC.element_to_be_clickable((By.XPATH, "//div[@id='marketplaces-menu']"))
                            )
                            marketplaces_menu.click()
                            time.sleep(3)  # Longer wait for menu to fully open
                            
                            # Re-find marketplace elements after re-opening menu
                            marketplace_elements = self.driver.find_elements(
                                By.XPATH,
                                "//div[@id='marketplaces-menu']//div[contains(@class,'marketplaces-menu__link')]",
                            )
                            print(f"📊 Re-found {len(marketplace_elements)} marketplace elements after re-opening menu")
                            
                        except Exception as reopen_e:
                            print(f"⚠️ Failed to re-open marketplace menu: {reopen_e}")
                        
                    except Exception as temp_e:
                        print(
                            f"⚠️ Temporary index 1 click failed: {temp_e}, proceeding normally"
                        )

                target_element = marketplace_elements[marketplace_index]

                # Scroll element into view within the dropdown container
                try:
                    # First try to find the scrollable container
                    dropdown_container = self.driver.find_element(
                        By.XPATH,
                        "//div[@id='marketplaces-scroll-wrapper']//div[@class='rounded border marketplaces-menu__link mb-3 js-toggle-wrap']",
                    )

                    # Scroll within the dropdown container to make target element visible
                    self.driver.execute_script(
                        """
                        var container = arguments[0];
                        var element = arguments[1];
                        var containerRect = container.getBoundingClientRect();
                        var elementRect = element.getBoundingClientRect();
                        
                        if (elementRect.bottom > containerRect.bottom || elementRect.top < containerRect.top) {
                            element.scrollIntoView({behavior: 'smooth', block: 'center', inline: 'nearest'});
                        }
                    """,
                        dropdown_container,
                        target_element,
                    )
                    time.sleep(1)  # Wait for scroll to complete

                except Exception as scroll_e:
                    print(f"⚠️ Could not scroll to marketplace element: {scroll_e}")
                    # Fallback: try regular scroll
                    try:
                        self.driver.execute_script(
                            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                            target_element,
                        )
                        time.sleep(0.5)
                    except Exception:
                        pass

                # Click the marketplace element to switch
                try:
                    # Wait for the target element to be clickable
                    clickable_element = WebDriverWait(self.driver, 10).until(
                        EC.element_to_be_clickable(target_element)
                    )
                    clickable_element.click()
                    print(f"✅ Clicked marketplace element {marketplace_index}")

                    time.sleep(2)

                    # Debug: Check what marketplace was actually selected
                    if marketplace_index == 0:
                        print("🔍 Debugging index 0 click - checking what marketplace was selected...")
                        try:
                            # Check for both USA and Canada text to debug what happened
                            canada_elements = target_element.find_elements(By.XPATH, ".//h4[contains(text(),'Canada')]")
                            usa_elements = target_element.find_elements(By.XPATH, ".//h4[contains(text(),'USA')]")
                            
                            if canada_elements:
                                print("🇨🇦 DEBUG: Canada element found in index 0 - bug fix may not have worked")
                            if usa_elements:
                                print("🇺🇸 DEBUG: USA element found in index 0 - bug fix worked correctly")
                            if not canada_elements and not usa_elements:
                                print("🔍 DEBUG: Neither USA nor Canada found - checking marketplace content...")
                                marketplace_text = target_element.text
                                print(f"🔍 Marketplace content: {marketplace_text[:100]}...")
                                
                        except Exception as debug_e:
                            print(f"⚠️ Debug check failed: {debug_e}")

                    # Look for USA text in multiple possible locations after clicking
                    usa_found = False
                    usa_selectors = [
                        ".//h4[contains(text(),'USA')]",  # Within the clicked element
                        ".//span[contains(text(),'USA')]",  # Alternative span element
                        ".//div[contains(text(),'USA')]",   # Alternative div element
                        ".//h3[contains(text(),'USA')]",    # Alternative h3 element
                        ".//h5[contains(text(),'USA')]",    # Alternative h5 element
                    ]

                    for selector in usa_selectors:
                        try:
                            if selector.startswith(".//"):
                                # Relative to target_element
                                usa_element = target_element.find_element(
                                    By.XPATH, selector
                                )
                            else:
                                # Global search
                                usa_element = self.driver.find_element(
                                    By.XPATH, selector
                                )

                            if usa_element and usa_element.is_displayed():
                                print(
                                    f"🇺🇸 Found USA marketplace with selector: {selector}"
                                )
                                time.sleep(1)
                                usa_element.click()
                                usa_found = True
                                break
                        except Exception:
                            continue

                    if not usa_found:
                        print(
                            "⚠️ USA marketplace not found - might already be selected or not available"
                        )

                    time.sleep(2)  # Wait for page reload
                except TimeoutException:
                    print(
                        f"⏰ Marketplace element {marketplace_index} not clickable within timeout"
                    )
                    # Fallback: try JavaScript click
                    try:
                        self.driver.execute_script(
                            "arguments[0].click();", target_element
                        )
                        print(
                            f"✅ JavaScript clicked marketplace element {marketplace_index}"
                        )
                        time.sleep(2)
                    except Exception as js_e:
                        print(f"❌ JavaScript click also failed: {js_e}")
                        return {
                            "success": False,
                            "error": f"Could not click marketplace {marketplace_index}",
                        }
                except Exception as e:
                    print(f"⚠️ Error clicking marketplace element: {e}")
                    return {"success": False, "error": str(e)}
                return {
                    "success": True,
                    "message": f"Switched to marketplace {marketplace_index}",
                }
            else:
                return {"success": False, "error": "Marketplace index out of range"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def _export_current_marketplace_data(
        self,
        marketplace_name: str,
        export_button_xpath: str = None,
        report_type: str = "extended_info",
    ) -> Dict[str, Any]:
        """Export data for the current marketplace"""
        try:
            print(f"📊 Starting export for marketplace: {marketplace_name}")

            def select_first_day(second_day_container: bool = False):
                container_value = "1"
                if second_day_container:
                    container_value = "2"

                first_day_element = self.wait.until(
                    EC.element_to_be_clickable(
                        (
                            By.XPATH,
                            f"(//div[@class='dayContainer'])[{container_value}]//span[contains(@class,'flatpickr-day') and text()='1'][1]",
                        )
                    )
                )
                first_day_element.click()
                logger.info("First day selected")
                time.sleep(1)
                return True

            # Step 7: Select last day of month
            def select_last_day(second_day_container: bool = False):
                container_value = "1"
                if second_day_container:
                    container_value = "2"

                # Try primary xpath first
                primary_xpath = f"(//div[@class='dayContainer'])[{container_value}]//span[contains(@class,'nextMonthDay hidden')]/preceding-sibling::span[1]"

                # Fallback xpath
                fallback_xpath = f"(//div[@class='dayContainer'])[{container_value}]//span[@class='flatpickr-day ' or @class='flatpickr-day' or @class='flatpickr-day selected endRange'][last()]"

                last_day_element = None

                # Try primary xpath first
                try:
                    last_day_element = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, primary_xpath))
                    )
                    logger.info("Last day found using primary xpath")
                except Exception as e:
                    logger.warning(f"Primary xpath failed: {e}")

                    try:
                        last_day_element = self.wait.until(
                            EC.element_to_be_clickable((By.XPATH, fallback_xpath))
                        )
                        logger.info("Last day found using fallback xpath")
                    except Exception as fallback_e:
                        logger.error(
                            f"Both xpaths failed: primary={e}, fallback={fallback_e}"
                        )
                        raise Exception(
                            f"Could not find last day element with either xpath"
                        )

                time.sleep(1)
                last_day_element.click()
                logger.info("Last day selected")
                time.sleep(1)
                return True

            # Step 1: Handle modal dismissal
            # self._dismiss_modal_with_retry()
            # General xpath
            custom_date_range_xpath = "//a[@range='custom']"
            time.sleep(1)
            if report_type == "extended_info":
                # Step 2: Click 'Group by' button with intercept handling
                group_by_locator = (
                    By.XPATH,
                    "(//span[@class='mr-1' and contains(text(),'Group by')])[1]",
                )
                time.sleep(1)
                self._click_with_intercept_handling(
                    group_by_locator, "Clicking 'Group by' button"
                )
                logger.info("Group by button clicked")
                time.sleep(1)

                # Step 3: Select 'By Month' option
                print("📅 Selecting 'By Month' option...")
                by_month_dropdown = self.wait.until(
                    EC.element_to_be_clickable(
                        (
                            By.XPATH,
                            "//li[contains(@id,'select2-tableSelect-result') and contains(text(),'Month')]",
                        )
                    )
                )
                by_month_dropdown.click()
                logger.info("By month option selected")
                time.sleep(1)

            if report_type == "product_summary":
                grid_result = self._wait_for_element_visibility(
                    element_id="productSummaryGrid",
                    element_name="productSummaryGrid",
                    max_attempts=300,
                    wait_interval=1,
                )

                if not grid_result["success"]:
                    return {"success": False, "error": grid_result["error"]}

            if report_type == "pnl":
                selected_period_xpath = "//div[contains(text(),'Selected period')]"

                selected_period_pnl = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, selected_period_xpath))
                )
                selected_period_pnl.click()
                last_month = self.wait.until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//button[@data-range='last-month']")
                    )
                )
                last_month.click()
                time.sleep(1)

            else:
                print("🗓️ Opening custom date range...")
                time.sleep(2)
                custom_range_btn = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, custom_date_range_xpath))
                )
                custom_range_btn.click()
                logger.info("Custom range button clicked")
                time.sleep(1)
                print("📆 Opening date picker...")
                logger.info("Date picker opened")
                time.sleep(1)

                time.sleep(1)
                self._retry_with_stale_element_handling(
                    select_first_day, "Selecting first day of month"
                )
                time.sleep(1)

                self._retry_with_stale_element_handling(
                    select_last_day, "Selecting last day of month"
                )

            print("🎯 Clicking Export Button...")
            # Use the reusable export button handler
            if export_button_xpath is None:
                export_button_xpath = "(//button[contains(text(),'Export') and @data-original-title='Export with the current configurations.' ])[1]"

            export_result = self._handle_export_button_click(
                report_type, export_button_xpath
            )
            if not export_result["success"]:
                return {
                    "success": False,
                    "error": export_result["error"],
                    "marketplace_name": marketplace_name,
                }

            print("🎯 Export button clicked, checking for save dialog...")

            # Simple dialog handling - wait and try basic methods
            print("🔧 Handling download dialog with simple approach...")
            time.sleep(3)  # Wait for dialog to appear

            print("🗓️ Opening custom date range for SECOND day container...")

            if report_type == "pnl":
                selected_period_pnl.click()
                time.sleep(1)
                previous_month_btn = self.wait.until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//span[@class='flatpickr-prev-month']")
                    )
                )
                previous_month_btn.click()
                time.sleep(1)
                self._retry_with_stale_element_handling(
                    select_first_day, "Selecting first day of month"
                )
                time.sleep(1)

                self._retry_with_stale_element_handling(
                    select_last_day, "Selecting last day of month"
                )
                time.sleep(1)

            else:
                custom_range_btn.click()
                self._retry_with_stale_element_handling(
                    lambda: select_first_day(True),
                    "Selecting First day of month in SECOND DAY CONTAINER",
                )
                self._retry_with_stale_element_handling(
                    lambda: select_last_day(True),
                    "Selecting Last day of month in SECOND DAY CONTAINER",
                )
                time.sleep(1)

            # TRY TO CLICK EXPORT BUTTON
            export_result = self._handle_export_button_click(
                report_type, export_button_xpath
            )
            if not export_result["success"]:
                return {
                    "success": False,
                    "error": export_result["error"],
                    "marketplace_name": marketplace_name,
                }

            print("🎯 Export button clicked, checking for save dialog...")
            print("🔧 Handling download dialog with simple approach...")
            time.sleep(3)

            # Move downloaded files to organized folder structure
            self._move_downloaded_files(marketplace_name)

            return {"success": True}

        except TimeoutException as e:
            error_msg = f"Timeout waiting for element: {str(e)}"
            logger.error(error_msg)
            print(f"⏰ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "marketplace_name": marketplace_name,
            }
        except Exception as e:
            error_msg = f"Export failed for marketplace {marketplace_name}: {str(e)}"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "marketplace_name": marketplace_name,
            }

    def _wait_for_element_visibility(
        self,
        element_id: str = None,
        element_xpath: str = None,
        element_name: str = None,
        max_attempts: int = 300,
        wait_interval: int = 1,
    ) -> Dict[str, Any]:
        """
        Wait for an element to be visible with retry logic.

        Args:
            element_id: ID of the element to wait for (e.g., "productSummaryGrid")
            element_xpath: XPath of the element to wait for
            element_name: Human-readable name for logging (defaults to element_id or xpath)
            max_attempts: Number of retry attempts (default: 20)
            wait_interval: Seconds to wait between attempts (default: 1)

        Returns:
            Dict with success status and element or error message
        """
        if not element_id and not element_xpath:
            return {
                "success": False,
                "error": "Either element_id or element_xpath must be provided",
            }

        # Determine element locator and name for logging
        if element_id:
            locator = (By.ID, element_id)
            display_name = element_name or element_id
        else:
            locator = (By.XPATH, element_xpath)
            display_name = element_name or f"element with xpath: {element_xpath}"

        print(f"⏳ Waiting for {display_name} to load...")

        for attempt in range(1, max_attempts + 1):
            try:
                element = self.driver.find_element(*locator)
                if element and element.is_displayed():
                    print(
                        f"✅ {display_name} found and visible after {attempt} attempt(s)"
                    )
                    return {"success": True, "element": element}
            except Exception:
                pass

            print(
                f"🔄 Attempt {attempt}/{max_attempts}: {display_name} not yet visible, waiting {wait_interval} second(s)..."
            )
            time.sleep(wait_interval)

        error_msg = f"{display_name} not found after {max_attempts} attempts ({max_attempts * wait_interval} seconds)"
        print(f"❌ {error_msg}")
        return {"success": False, "error": error_msg}

    def _handle_export_button_click(
        self, report_type: str, export_button_xpath: str
    ) -> Dict[str, Any]:
        """
        Handle different export button clicking patterns based on report type.

        Args:
            report_type: Type of report (extended_info, product_summary, pnl, payouts)
            export_button_xpath: Default export button xpath

        Returns:
            Dict with success status and any error messages
        """
        try:
            if report_type == "product_summary":
                # Product summary has a different export flow
                print("🎯 Using product_summary export flow...")

                # Wait for productSummaryGrid to be visible with retry logic
                grid_result = self._wait_for_element_visibility(
                    element_id="productSummaryGrid",
                    element_name="productSummaryGrid",
                    max_attempts=300,
                    wait_interval=1,
                )

                if not grid_result["success"]:
                    return {"success": False, "error": grid_result["error"]}

                # Step 1: Click the dropdown export button
                dropdown_export_button = (
                    '//div[@class="dropdown"]/button[@id="dropdownExportButton"]'
                )
                dropdown_locator = (By.XPATH, dropdown_export_button)
                self._click_with_intercept_handling(
                    dropdown_locator, "Clicking Dropdown Export Button"
                )
                time.sleep(1)

                # Step 2: Click the dashboard export button
                dashboard_export_button = '//button[@id="dashboard-export"]'
                dashboard_locator = (By.XPATH, dashboard_export_button)
                self._click_with_intercept_handling(
                    dashboard_locator, "Clicking Dashboard Export Button"
                )
                time.sleep(1)

            elif report_type == "pnl":
                print("🎯 Using pnl (Profit and Loss) export flow...")
                dropdown_export_button = '//button[@id="dropdownExportButton"]'
                dropdown_locator = (By.XPATH, dropdown_export_button)
                self._click_with_intercept_handling(
                    dropdown_locator, "Clicking Dropdown Export Button"
                )
                time.sleep(1)
                dashboard_export_button = '//button[text()="Export to CSV"]'
                dashboard_locator = (By.XPATH, dashboard_export_button)
                self._click_with_intercept_handling(
                    dashboard_locator, "Clicking Dashboard Export Button"
                )
                time.sleep(1)
            else:
                # Default export flow for extended_info, pnl, payouts
                print(f"🎯 Using default export flow for {report_type}...")
                export_locator = (By.XPATH, export_button_xpath)
                self._click_with_intercept_handling(
                    export_locator, "Clicking Export Button"
                )

            print("🎯 Export button click completed successfully")
            return {"success": True}

        except Exception as e:
            error_msg = f"Export button click failed: {str(e)}"
            print(f"❌ {error_msg}")
            return {"success": False, "error": error_msg}

    def _export_payouts_marketplace_data(self, marketplace_name: str) -> Dict[str, Any]:
        """Export payouts data for the current marketplace - handles date range selection"""
        try:
            print(f"📊 Starting payouts export for marketplace: {marketplace_name}")

            # Get current and last month names for filtering
            from datetime import datetime, timedelta

            current_date = datetime.now()
            current_month = current_date.strftime("%b").lower()  # e.g., "aug"
            current_year = current_date.year  # e.g., 2025

            # Handle last month - if January, last month is December of previous year
            last_month_date = current_date - timedelta(days=32)
            last_month = last_month_date.strftime("%b").lower()  # e.g., "jul" or "dec"
            last_month_year = (
                last_month_date.year
            )  # Could be previous year if current month is January

            print(
                f"📅 Looking for payouts in: {last_month} {last_month_year} and {current_month} {current_year}"
            )

            time.sleep(1)

            # Step 1: Wait for loading overlays to disappear, then click the dropdown button
            try:
                # Wait for any loading overlays to disappear first
                print("⏳ Waiting for loading overlays to disappear...")
                self._wait_for_loading_overlay_to_disappear(max_wait=10)

                # Additional specific wait for card-loader
                try:
                    WebDriverWait(self.driver, 10).until_not(
                        EC.presence_of_element_located(
                            (By.CSS_SELECTOR, ".card-loader")
                        )
                    )
                    print("✅ Card loader disappeared")
                except Exception:
                    print("⚠️ Card loader timeout, proceeding anyway")

                print("🎯 Clicking payouts settlements button...")
                payouts_button_locator = (
                    By.XPATH,
                    "//button[@id='payoutsSettlementsButton']",
                )

                # Use the existing click with intercept handling method
                payouts_button = self._click_with_intercept_handling(
                    payouts_button_locator,
                    "Clicking payouts settlements button",
                    max_attempts=5,
                )
                time.sleep(2)  # Wait for dropdown to appear

            except Exception as e:
                print(f"❌ Failed to click payouts settlements button: {e}")
                return {
                    "success": False,
                    "error": f"Could not find payouts settlements button: {str(e)}",
                    "marketplace_name": marketplace_name,
                }

            # Step 2: Wait for dropdown menu to appear and scroll it to load all options
            try:
                print("📋 Waiting for dropdown menu to appear...")
                dropdown_menu = self.wait.until(
                    EC.presence_of_element_located(
                        (By.ID, "payoutsSettlementsDropdownMenu")
                    )
                )

                # Scroll the dropdown to load all options
                print("📜 Scrolling dropdown to load all date ranges...")
                self.driver.execute_script(
                    "arguments[0].scrollTop = arguments[0].scrollHeight;", dropdown_menu
                )
                time.sleep(1)

                # Scroll back to top to see all options
                self.driver.execute_script("arguments[0].scrollTop = 0;", dropdown_menu)
                time.sleep(1)

            except Exception as e:
                print(f"❌ Failed to find dropdown menu: {e}")
                return {
                    "success": False,
                    "error": f"Could not find dropdown menu: {str(e)}",
                    "marketplace_name": marketplace_name,
                }

            # Step 3: Find and process each date range for current and last month
            try:
                print("🔍 Looking for current and last month date ranges...")

                # Find the scrollable container within the dropdown
                scrollable_container = None
                try:
                    scrollable_container = dropdown_menu.find_element(
                        By.XPATH, ".//div[@class='overflow-auto']"
                    )
                    print("✅ Found scrollable container")
                except Exception:
                    print("⚠️ Could not find scrollable container, using dropdown menu")
                    scrollable_container = dropdown_menu

                # Ensure we start from the top (the ranges we need are in the top 8)
                print(
                    "📜 Positioning at top of dropdown - target ranges should be visible..."
                )
                self.driver.execute_script(
                    "arguments[0].scrollTop = 0;", scrollable_container
                )
                time.sleep(1)

                # Find all date range elements (small tags)
                date_elements = dropdown_menu.find_elements(
                    By.XPATH, ".//small[text()]"
                )
                print(f"📅 Found {len(date_elements)} total date ranges")

                # Filter for current and last month ranges, skip blank ones
                matching_elements = []
                for element in date_elements:
                    try:
                        date_text = element.text.strip()

                        # Skip blank or empty date ranges
                        if not date_text:
                            print("⏭️ Skipping blank date range element")
                            continue

                        # Additional validation - check if element is interactable
                        if not element.is_displayed() or not element.is_enabled():
                            print(f"⏭️ Skipping non-interactable element: {date_text}")
                            continue

                        date_text_lower = date_text.lower()
                        # Only process if it contains current or last month with correct year
                        current_month_match = (
                            current_month in date_text_lower
                            and str(current_year) in date_text
                        )
                        last_month_match = (
                            last_month in date_text_lower
                            and str(last_month_year) in date_text
                        )

                        if current_month_match or last_month_match:
                            matching_elements.append(element)
                            print(f"✅ Match found: {date_text}")

                    except Exception as e:
                        print(f"⚠️ Could not read date element: {e}")
                        continue

                if not matching_elements:
                    print("⚠️ No matching date ranges found for current/last month")
                    return {
                        "success": False,
                        "error": "No date ranges found for current or last month",
                        "marketplace_name": marketplace_name,
                    }

                print(f"🎯 Processing {len(matching_elements)} matching date ranges...")
                exported_ranges = []
                # Process each matching date range individually
                for i, element in enumerate(matching_elements):
                    # Close any open dropdowns/modals first
                    try:
                        self.driver.find_element(By.TAG_NAME, "body").click()
                        time.sleep(0.5)
                    except Exception:
                        pass

                    # Wait for any overlays to disappear
                    self._wait_for_loading_overlay_to_disappear()

                    payouts_button.click()
                    time.sleep(0.5)

                    try:
                        range_text = (
                            element.text.strip()
                        )  # Get range_text for all elements

                        if i == 0:
                            r_text = "Export the initial report, because we cannot export the first one"
                            print(f"✅ {r_text}")

                            export_button = self.driver.find_element(
                                By.XPATH, "//button[@id='dropdownPayoutsExportButton']"
                            )
                            time.sleep(0.5)
                            if (
                                export_button.is_displayed()
                                and export_button.is_enabled()
                            ):
                                export_button.click()
                                time.sleep(0.5)

                            # Look for the Excel export option
                            try:
                                excel_btn = self.driver.find_element(
                                    By.XPATH, "//button[text()='Export to Excel']"
                                )
                                excel_btn.click()

                            except Exception:
                                # If Excel button not found, the first click might be enough
                                print(f"✅ Export initiated for range: {r_text}")

                            if export_result["success"]:
                                exported_ranges.append(r_text)
                                print(f"✅ Successfully exported: {r_text}")
                            else:
                                print(f"⚠️ Failed to export: {r_text}")
                        else:
                            print(
                                f"\n📊 Processing range {i+1}/{len(matching_elements)}: {range_text}"
                            )

                            # Double-check element is still valid before proceeding
                            if not range_text:
                                print("⚠️ Range text is empty, skipping this element")
                                continue

                            if not element.is_displayed() or not element.is_enabled():
                                print(
                                    f"⚠️ Element for '{range_text}' is not interactable, skipping"
                                )
                                continue

                            # First try simple scroll into view
                            print("📜 Scrolling element into view...")
                            try:
                                self.driver.execute_script(
                                    "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
                                    element,
                                )
                                time.sleep(1)
                            except Exception as scroll_error:
                                print(f"⚠️ Simple scroll failed: {scroll_error}")

                            # Backup: Scroll element into view within the scrollable container
                            try:
                                self.driver.execute_script(
                                    """
                                    var container = arguments[0];
                                    var element = arguments[1];
                                    var containerRect = container.getBoundingClientRect();
                                    var elementRect = element.getBoundingClientRect();
                                    
                                    if (elementRect.bottom > containerRect.bottom || elementRect.top < containerRect.top) {
                                        var scrollTop = container.scrollTop;
                                        var elementOffset = element.offsetTop - container.offsetTop;
                                        var centerOffset = (container.clientHeight / 2) - (element.offsetHeight / 2);
                                        container.scrollTop = elementOffset - centerOffset;
                                    }
                                    """,
                                    scrollable_container,
                                    element,
                                )
                                time.sleep(1)
                            except Exception as container_scroll_error:
                                print(
                                    f"⚠️ Container scroll failed: {container_scroll_error}"
                                )

                            # Click the date range to select it
                            element.click()
                            print(f"✅ Selected date range: {range_text}")
                            time.sleep(1)

                            # Export this specific range
                            export_result = self._export_single_payout_range(range_text)
                            if export_result["success"]:
                                exported_ranges.append(range_text)
                                print(f"✅ Successfully exported: {range_text}")
                            else:
                                print(
                                    f"⚠️ Failed to export: {range_text} - {export_result.get('error', 'Unknown error')}"
                                )

                        # Brief pause between exports
                        time.sleep(2)

                    except Exception as element_error:
                        range_text = (
                            getattr(element, "text", "Unknown")
                            if hasattr(element, "text")
                            else f"Element {i}"
                        )
                        print(
                            f"⚠️ Could not process date element {range_text}: {element_error}"
                        )
                        continue

                print(
                    f"\n🎉 Export summary: {len(exported_ranges)}/{len(matching_elements)} ranges exported successfully"
                )

                # After successful export, click payoutsSettlementsButton again to reset for next date range
                try:
                    print(
                        "🔄 Clicking payouts settlements button again to reset for next export..."
                    )

                    # Close any open dropdowns/modals first
                    try:
                        self.driver.find_element(By.TAG_NAME, "body").click()
                        time.sleep(0.5)
                    except Exception:
                        pass

                    # Wait for any overlays to disappear
                    self._wait_for_loading_overlay_to_disappear()

                    payouts_button_reset = self.wait.until(
                        EC.element_to_be_clickable(
                            (By.XPATH, "//button[@id='payoutsSettlementsButton']")
                        )
                    )
                    payouts_button_reset.click()
                    time.sleep(1)  # Brief wait after click
                    print("✅ Successfully reset payouts settlements button")
                except Exception as e:
                    print(
                        f"⚠️ Could not click payouts settlements button for reset: {e}"
                    )
                    # Don't fail the export if reset fails, just log it

                return {
                    "success": len(exported_ranges) > 0,
                    "marketplace_name": marketplace_name,
                    "total_ranges": len(matching_elements),
                    "exported_ranges": exported_ranges,
                    "message": f"Exported {len(exported_ranges)} out of {len(matching_elements)} date ranges",
                }

            except Exception as e:
                print(f"❌ Failed to process date ranges: {e}")
                return {
                    "success": False,
                    "error": f"Failed to select date ranges: {str(e)}",
                    "marketplace_name": marketplace_name,
                }

            except Exception as e:
                print(f"❌ Failed to process date ranges: {e}")
                return {
                    "success": False,
                    "error": f"Failed to select date ranges: {str(e)}",
                    "marketplace_name": marketplace_name,
                }

        except Exception as e:
            error_msg = (
                f"Payouts export failed for marketplace {marketplace_name}: {str(e)}"
            )
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "marketplace_name": marketplace_name,
            }

    def _export_single_payout_range(self, range_text: str) -> Dict[str, Any]:
        """Export a single payout date range"""
        try:
            print(f"🔄 Exporting range: {range_text}")

            # Look for and click export button
            time.sleep(1)  # Brief wait before looking for export button

            # Try the specific export button selector
            export_selectors = [
                "//button[@id='dropdownPayoutsExportButton']",
                "//button[contains(text(),'Export') and contains(@class,'btn')]",
                "//button[@title='Export' or @data-original-title='Export']",
                "//button[contains(@id,'export')]",
            ]

            export_clicked = False
            for selector in export_selectors:
                try:
                    export_button = self.driver.find_element(By.XPATH, selector)
                    if export_button.is_displayed() and export_button.is_enabled():
                        export_button.click()
                        time.sleep(0.5)

                        # Look for the Excel export option
                        try:
                            excel_btn = self.driver.find_element(
                                By.XPATH, "//button[text()='Export to Excel']"
                            )
                            excel_btn.click()
                            print(f"✅ Exported to Excel for range: {range_text}")
                            export_clicked = True
                            break
                        except Exception:
                            # If Excel button not found, the first click might be enough
                            print(f"✅ Export initiated for range: {range_text}")
                            export_clicked = True
                            break

                except Exception:
                    continue

            if not export_clicked:
                print("⚠️ No export button found, trying generic approach...")
                # Fallback: try any clickable button that might be export
                generic_buttons = self.driver.find_elements(
                    By.XPATH,
                    "//button[contains(@class,'btn') and not(contains(@class,'dropdown'))]",
                )
                for button in generic_buttons:
                    try:
                        if button.is_displayed() and button.is_enabled():
                            button_text = (
                                button.get_attribute("textContent") or button.text
                            )
                            if any(
                                word in button_text.lower()
                                for word in ["export", "download", "csv", "excel"]
                            ):
                                button.click()
                                print(
                                    f"✅ Clicked generic export button: {button_text}"
                                )
                                export_clicked = True
                                break
                    except Exception:
                        continue

            if export_clicked:
                time.sleep(2)  # Wait for download to start

                # Move downloaded files without changing filename
                self._move_downloaded_files()

                return {"success": True, "range": range_text}
            else:
                return {
                    "success": False,
                    "error": "Could not find export button",
                    "range": range_text,
                }

        except Exception as e:
            print(f"❌ Export failed for range {range_text}: {e}")
            return {"success": False, "error": str(e), "range": range_text}

    def close_driver(self) -> None:
        """
        Close the WebDriver instance gracefully.
        """
        try:
            if self.driver:
                # Check if session is still alive before trying to quit
                if self._is_session_alive():
                    self.driver.quit()
                    logger.info("WebDriver closed successfully")
                else:
                    logger.info("WebDriver session was already closed")

                self.driver = None
                self.wait = None
        except Exception as e:
            error_str = str(e).lower()
            if any(
                phrase in error_str
                for phrase in [
                    "window already closed",
                    "no such window",
                    "chrome not reachable",
                    "invalid session",
                    "web view not found",
                ]
            ):
                logger.info("WebDriver session was already closed/invalid")
            else:
                logger.error(f"Error closing WebDriver: {str(e)}")

            # Always clear the driver reference
            self.driver = None
            self.wait = None

    # Convenience wrapper functions for easy access to each report type
    def export_extended_info_table_report(self) -> Dict[str, Any]:
        """
        Export extended info table report.
        URL: https://sellerise.com/sales-profit?section=extendedInfoTable
        """
        return self.navigate_to_export("extended_info")

    def export_product_summary_table_report(self) -> Dict[str, Any]:
        """
        Export product summary table report.
        URL: https://sellerise.com/sales-profit?section=productSummaryTable
        """
        return self.navigate_to_export("product_summary")

    def export_pnl_report_direct(self) -> Dict[str, Any]:
        """
        Export P&L report directly.
        URL: https://sellerise.com/pnl
        """
        return self.navigate_to_export("pnl")

    def export_payouts_report_direct(self) -> Dict[str, Any]:
        """
        Export payouts report directly.
        URL: https://sellerise.com/payouts
        """
        return self.navigate_to_export("payouts")

    def test_google_drive_upload_single_marketplace(self) -> Dict[str, Any]:
        """
        Test Google Drive upload with just one marketplace (for testing purposes).
        This method will only export from the first marketplace to verify Google Drive integration.
        """
        print("🧪 Starting Google Drive upload test with single marketplace...")

        try:
            if not self.driver:
                raise WebDriverException("Driver not initialized")

            # Track current report type for Google Sheets integration
            self._current_report_type = "payouts"

            # Create download folder for this report type
            download_folder = self._create_download_folder("payouts")
            self._update_download_preferences(download_folder)

            # Call payouts export with testing parameter
            return self._export_payouts_report(single_marketplace_only=True)

        except Exception as e:
            error_msg = f"Test export navigation failed: {str(e)}"
            logger.error(error_msg)
            print(f"❌ {error_msg}")
            return {"success": False, "error": error_msg}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        _ = exc_type, exc_val, exc_tb  # Suppress unused parameter warnings
        self.close_driver()
        return False  # Don't suppress exceptions

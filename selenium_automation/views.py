import logging
import subprocess
import os
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from .selenium_driver import SeleniumDriverManager

logger = logging.getLogger(__name__)


def get_sellerise_credentials():
    """
    Get Sellerise credentials from environment variables.

    Returns:
        dict: Credentials dictionary with email and password

    Raises:
        ValueError: If credentials are not found in environment variables
    """
    email = os.getenv("SELLERISE_EMAIL")
    password = os.getenv("SELLERISE_PASSWORD")

    if not email or not password:
        raise ValueError(
            "Sellerise credentials not found. Please set SELLERISE_EMAIL and SELLERISE_PASSWORD environment variables."
        )

    return {"email": email, "password": password}


# Global session tracker to manage active browser sessions
active_sessions = []


def _cleanup_dead_sessions():
    """
    Helper function to clean up dead sessions that were closed manually via VNC.
    """
    global active_sessions
    cleaned_count = 0

    for session in active_sessions[
        :
    ]:  # Copy list to avoid modification during iteration
        try:
            # Try to get current URL to test if session is still alive
            if session.driver and session.driver.current_url:
                continue  # Session is still alive
        except Exception:
            # Session is dead (browser was closed manually)
            try:
                session.close_driver()
            except Exception:
                pass  # Already dead
            active_sessions.remove(session)
            cleaned_count += 1

    return cleaned_count


def _force_cleanup_all_sessions():
    """
    Force close ALL active Selenium sessions and clear the tracker.
    Used at the start of new runs to ensure clean state.
    """
    global active_sessions
    cleanup_count = 0

    print("🧹 Force cleaning all active Selenium sessions...")
    logger.info("Starting force cleanup of all active sessions")

    # Try to gracefully close tracked sessions first
    for session in active_sessions[:]:
        try:
            if session.driver:
                try:
                    current_url = session.driver.current_url
                    print(f"🔴 Closing session with URL: {current_url}")
                except:
                    print("🔴 Closing session (URL unavailable)")

                session.close_driver()
                cleanup_count += 1
            else:
                cleanup_count += 1
        except Exception as e:
            logger.warning(f"Error closing session: {e}")
            print(f"⚠️ Error closing session: {e}")
            cleanup_count += 1

    # Clear the entire list
    active_sessions.clear()

    # Additional cleanup through Selenium Grid if available
    _cleanup_selenium_grid_sessions()

    # Additional system-level cleanup for any orphaned Chrome processes
    _kill_orphaned_chrome_processes()

    print(f"✅ Cleaned up {cleanup_count} tracked sessions")
    logger.info(f"Force cleanup completed: {cleanup_count} sessions closed")
    return cleanup_count


def _cleanup_selenium_grid_sessions():
    """
    Try to cleanup sessions through Selenium Grid API.
    """
    try:
        import requests
        from django.conf import settings

        # Get Selenium Grid status and active sessions
        grid_url = f"http://{settings.SELENIUM_HUB_HOST}:{settings.SELENIUM_HUB_PORT}"

        # Try to get active sessions
        response = requests.get(f"{grid_url}/grid/api/testsession", timeout=5)
        if response.status_code == 200:
            sessions = response.json()
            if sessions:
                print(f"🌐 Found {len(sessions)} active Grid sessions")

                # Try to delete each session
                for session in sessions:
                    try:
                        session_id = session.get("id")
                        if session_id:
                            delete_response = requests.delete(
                                f"{grid_url}/wd/hub/session/{session_id}", timeout=5
                            )
                            if delete_response.status_code in [200, 404]:
                                print(f"🗑️ Deleted Grid session: {session_id}")
                    except Exception as e:
                        logger.warning(f"Failed to delete Grid session: {e}")
            else:
                print("✅ No active Grid sessions found")
        else:
            print("⚠️ Could not connect to Selenium Grid for session cleanup")

    except Exception as e:
        logger.warning(f"Grid session cleanup failed: {e}")
        print(f"⚠️ Grid session cleanup failed: {e}")


def _kill_orphaned_chrome_processes():
    """
    Kill any orphaned Chrome processes that might still be running.
    Uses Docker/container-friendly commands.
    """
    import subprocess
    import os
    import signal

    try:
        # Try multiple methods to find and kill Chrome processes
        killed_count = 0

        # Method 1: Use ps and grep (more universal than pkill)
        try:
            # Find Chrome processes
            result = subprocess.run(
                ["ps", "aux"], capture_output=True, text=True, timeout=10
            )

            if result.returncode == 0:
                lines = result.stdout.split("\n")
                for line in lines:
                    if "chrome" in line.lower() or "chromedriver" in line.lower():
                        # Extract PID (second column)
                        parts = line.split()
                        if len(parts) > 1 and parts[1].isdigit():
                            pid = int(parts[1])
                            try:
                                os.kill(pid, signal.SIGTERM)
                                killed_count += 1
                                print(f"🔴 Killed Chrome process PID: {pid}")
                            except (ProcessLookupError, PermissionError):
                                pass  # Process already dead or no permission

        except subprocess.TimeoutExpired:
            print("⏰ Timeout while searching for Chrome processes")
        except Exception as e:
            print(f"⚠️ Method 1 failed: {e}")

        # Method 2: Try killall if available
        try:
            subprocess.run(["killall", "chrome"], capture_output=True, timeout=5)
            subprocess.run(["killall", "chromedriver"], capture_output=True, timeout=5)
            killed_count += 1
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass  # killall not available or timeout

        if killed_count > 0:
            print(f"🔧 Killed {killed_count} Chrome processes")
            logger.info(
                f"Orphaned Chrome processes cleanup completed: {killed_count} processes"
            )
        else:
            print("✅ No Chrome processes found to kill")
            logger.info("No orphaned Chrome processes found")

    except Exception as e:
        logger.warning(f"Could not kill Chrome processes: {e}")
        print(f"⚠️ Could not kill Chrome processes: {e}")


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """
    Simple health check endpoint for Docker health checks.
    """
    return JsonResponse(
        {
            "status": "healthy",
            "service": "gocambria-export-bot",
            "active_sessions": len(active_sessions),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def run_browser(request):
    """
    Simple endpoint to run a Selenium browser for testing/viewing via VNC.
    Auto-cleans dead sessions before creating new ones.

    POST parameters:
        single_marketplace_only (bool, optional): If True, only process the first marketplace
        report_type (str, optional): Type of report to export. Options:
            - "extended_info": Export extended info table
            - "product_summary": Export product summary table
            - "pnl": Export P&L report
            - "payouts": Export payouts report (default)
            - None: Export all four report types
    """
    driver_manager = None
    try:
        credentials = get_sellerise_credentials()
    except ValueError as e:
        return JsonResponse({"success": False, "error": str(e)})

    # Get single marketplace option from request
    single_marketplace_only = (
        request.data.get("single_marketplace_only", False)
        if hasattr(request, "data")
        else False
    )
    if not single_marketplace_only:
        single_marketplace_only = (
            request.POST.get("single_marketplace_only", "false").lower() == "true"
        )
    else:
        print("Single Marketplace is TRUE")

    # Get report type from request
    report_type = None
    try:
        # Force cleanup ALL sessions for clean restart
        cleanup_count = _force_cleanup_all_sessions()
        # Create a browser instance
        driver_manager = SeleniumDriverManager()
        driver_manager.create_driver(
            headless=False
        )  # Non-headless so we can see it in VNC
        active_sessions.append(driver_manager)

        # Check if already authenticated by going to dashboard
        dashboard_result = driver_manager.navigate_to_url(
            "https://sellerise.com/dashboard"
        )

        if dashboard_result["success"]:
            export_result = None
            try:
                # Check if we're actually on the dashboard (already logged in)
                if "dashboard" in driver_manager.driver.current_url.lower():
                    # Already logged in, proceed directly to export
                    export_result = driver_manager.navigate_to_export(
                        report_type=report_type,
                        single_marketplace_only=single_marketplace_only,
                    )
                else:
                    # Not logged in, go through signin flow
                    login_result = driver_manager.login_to_sellerise(credentials)
                    if login_result["success"]:
                        # Navigate to export page after successful login
                        export_result = driver_manager.navigate_to_export(
                            report_type=report_type,
                            single_marketplace_only=single_marketplace_only,
                        )
                    else:
                        return JsonResponse(
                            {
                                "success": False,
                                "error": f"Login failed: {login_result.get('error', 'Unknown error')}",
                            },
                            status=400,
                        )

                # Capture final state before closing
                final_url = driver_manager.driver.current_url
                final_title = driver_manager.driver.title

            finally:
                # Always close the browser after the automation is complete
                try:
                    driver_manager.close_driver()
                    if driver_manager in active_sessions:
                        active_sessions.remove(driver_manager)
                except Exception as close_error:
                    logger.warning(f"Error closing driver: {close_error}")

            marketplace_mode_info = (
                "single marketplace only"
                if single_marketplace_only
                else "all marketplaces"
            )
            report_mode_info = (
                "all report types" if report_type is None else f"{report_type} report"
            )
            
            # Extract Google Drive upload information if available
            google_drive_info = ""
            drive_upload_result = None
            if export_result and isinstance(export_result, dict):
                drive_upload_result = export_result.get("google_drive_upload")
                if drive_upload_result and drive_upload_result.get("success"):
                    monthly_folder = drive_upload_result.get("monthly_folder", "2025-08")
                    uploaded_files = len(drive_upload_result.get("uploaded_files", []))
                    google_drive_info = f", Google Drive: {uploaded_files} files from {monthly_folder} folder uploaded"
                elif drive_upload_result and not drive_upload_result.get("success"):
                    google_drive_info = ", Google Drive upload failed"
            
            return JsonResponse(
                {
                    "success": True,
                    "message": f"Browser automation completed successfully. Final URL: {final_url}",
                    "current_url": final_url,
                    "title": final_title,
                    "export_result": export_result,
                    "info": f"Browser was automatically closed after completion ({marketplace_mode_info}, {report_mode_info}{google_drive_info})",
                    "session_count": len(active_sessions),
                    "cleaned_sessions": cleanup_count,
                    "single_marketplace_only": single_marketplace_only,
                    "report_type": report_type,
                    "google_drive_upload": drive_upload_result,
                }
            )
        else:
            driver_manager.close_driver()
            return JsonResponse(
                {
                    "success": False,
                    "error": dashboard_result.get("error", "Navigation failed"),
                },
                status=400,
            )

    except Exception as e:
        logger.error(f"Failed to run browser: {str(e)}")
        if driver_manager:
            driver_manager.close_driver()
        return JsonResponse(
            {"success": False, "error": f"Failed to run browser: {str(e)}"}, status=500
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def close_all_browsers(request):
    """
    Close all active browser sessions.
    """
    global active_sessions
    closed_count = 0

    try:
        for session in active_sessions[
            :
        ]:  # Copy list to avoid modification during iteration
            try:
                session.close_driver()
                active_sessions.remove(session)
                closed_count += 1
            except Exception as e:
                logger.warning(f"Error closing session: {e}")

        return JsonResponse(
            {
                "success": True,
                "message": f"Closed {closed_count} browser sessions",
                "remaining_sessions": len(active_sessions),
            }
        )

    except Exception as e:
        logger.error(f"Failed to close browsers: {str(e)}")
        return JsonResponse(
            {"success": False, "error": f"Failed to close browsers: {str(e)}"},
            status=500,
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def test_google_drive_upload(request):
    """
    Test Google Drive upload with single marketplace export.
    This endpoint will export from one marketplace and upload to Google Drive.
    """
    driver_manager = None
    try:
        credentials = get_sellerise_credentials()
    except ValueError as e:
        return JsonResponse({"success": False, "error": str(e)})

    try:
        # Force cleanup ALL sessions for clean restart
        cleanup_count = _force_cleanup_all_sessions()

        # Create a browser instance
        driver_manager = SeleniumDriverManager()
        driver_manager.create_driver(headless=False)  # Non-headless to see in VNC
        active_sessions.append(driver_manager)

        # Check if already authenticated by going to dashboard
        dashboard_result = driver_manager.navigate_to_url(
            "https://sellerise.com/dashboard"
        )

        if dashboard_result["success"]:
            export_result = None
            try:
                # Check if we're actually on the dashboard (already logged in)
                if "dashboard" in driver_manager.driver.current_url.lower():
                    # Already logged in, proceed directly to test export
                    print("🧪 Already logged in, starting Google Drive upload test...")
                    export_result = (
                        driver_manager.test_google_drive_upload_single_marketplace()
                    )
                else:
                    # Not logged in, go through signin flow
                    login_result = driver_manager.login_to_sellerise(credentials)
                    if login_result["success"]:
                        # Start Google Drive test after successful login
                        print(
                            "🧪 Login successful, starting Google Drive upload test..."
                        )
                        export_result = (
                            driver_manager.test_google_drive_upload_single_marketplace()
                        )
                    else:
                        return JsonResponse(
                            {
                                "success": False,
                                "error": f"Login failed: {login_result.get('error', 'Unknown error')}",
                            },
                            status=400,
                        )

                # Capture final state before closing
                final_url = driver_manager.driver.current_url
                final_title = driver_manager.driver.title

            finally:
                # Keep browser open for a moment to see results in VNC (optional)
                print("🎯 Test completed. Browser will close in 10 seconds...")
                import time

                time.sleep(10)

                # Close the browser after the test is complete
                try:
                    driver_manager.close_driver()
                    if driver_manager in active_sessions:
                        active_sessions.remove(driver_manager)
                except Exception as close_error:
                    logger.warning(f"Error closing driver: {close_error}")

            return JsonResponse(
                {
                    "success": True,
                    "message": f"Google Drive upload test completed successfully. Final URL: {final_url}",
                    "current_url": final_url,
                    "title": final_title,
                    "export_result": export_result,
                    "info": "Google Drive upload test - processed single marketplace only",
                    "session_count": len(active_sessions),
                    "cleaned_sessions": cleanup_count,
                }
            )
        else:
            driver_manager.close_driver()
            return JsonResponse(
                {
                    "success": False,
                    "error": dashboard_result.get("error", "Navigation failed"),
                },
                status=400,
            )

    except Exception as e:
        logger.error(f"Failed to run Google Drive upload test: {str(e)}")
        if driver_manager:
            driver_manager.close_driver()
        return JsonResponse(
            {
                "success": False,
                "error": f"Failed to run Google Drive upload test: {str(e)}",
            },
            status=500,
        )

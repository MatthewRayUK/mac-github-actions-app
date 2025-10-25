import threading
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, List

import rumps
from github import GithubConnection
from models import RepoStatus



class MyApp(rumps.App):
    def __init__(self) -> None:
        super(MyApp, self).__init__("⏳")
        self.workflow_info: List[RepoStatus] = []
        self.running: bool = True
        self.title: str = "⏳"
        self.last_refresh: datetime | None = None
        self.next_refresh: datetime | None = None

        self.previous_failed_repos: set[str] = set()

        self.quit_menu_item = rumps.MenuItem("Quit", callback=self.quit)
        self.menu: Any = [self.quit_menu_item]

        self.ui_timer: rumps.Timer | None = None
        self.start_background_thread()

    def start_background_thread(self) -> None:
        try:
            print("Getting initial data...")
            self.title = "⏳"

            initial_data = self.get_status_list()
            self.workflow_info = initial_data
            self.last_refresh = datetime.now(timezone.utc)
            self.next_refresh = self.last_refresh + timedelta(minutes=5)

            self.title = self.get_status_title()

            self.ui_timer = rumps.Timer(self.update_refresh_display, 1)
            self.ui_timer.start()

            threading.Thread(target=self.fetch_data_loop, daemon=True).start()

        except Exception as e:
            print(f"Failed to get initial data: {e}")
            self.title = "💀"
            self.ui_timer = rumps.Timer(self.update_refresh_display, 1)
            self.ui_timer.start()
            threading.Thread(target=self.fetch_data_loop, daemon=True).start()

    def get_status_list(self) -> List[RepoStatus]:
        gh = GithubConnection()
        workflows = gh.worker()
        return workflows
     

    def fetch_data_loop(self) -> None:
        while self.running:
            self.title = "⏳"
            try:
                print("Running worker to fetch data")
                new_workflow_info = self.get_status_list()

                self.workflow_info = new_workflow_info
                self.last_refresh = datetime.now(timezone.utc)
                self.next_refresh = self.last_refresh + timedelta(minutes=5)
                self.title = self.get_status_title()

                self.check_for_new_failures()

                print("Sleeping for 5 minutes...")
                time.sleep(300)

            except Exception as e:
                self.title = "💀"
                print(f"Error fetching status: {e}")
                print("Sleeping for 30 seconds...")
                time.sleep(30)
                continue

    def check_for_new_failures(self) -> None:
        current_failed_repos = {
            repo.repo_name for repo in self.workflow_info if repo.status == "failure"
        }

        new_failures = current_failed_repos - self.previous_failed_repos

        if new_failures:
            rumps.notification(
                title="Pipeline Failure Alert",
                subtitle="New failures detected",
                message="Open menu to see more information.",
            )
            print(f"New failures detected: {new_failures}")

        self.previous_failed_repos = current_failed_repos

    def update_refresh_display(self, _: Any) -> None:
        self.menu.clear()
        self._add_refresh_info()
        self._add_status_menu()
        self._add_final_menu_items()

    def _add_refresh_info(self) -> None:
        if self.last_refresh is not None and self.next_refresh is not None:
            time_since_refresh = datetime.now(timezone.utc) - self.last_refresh
            time_since_str = self.format_time_difference(time_since_refresh)

            time_until_refresh = self.next_refresh - datetime.now(timezone.utc)
            time_until_str = self.format_time_difference(time_until_refresh)

            time_until_refresh_seconds = time_until_refresh.total_seconds()

            if time_until_refresh_seconds <= 0:
                self.title = "⏳"
            else:
                self.title = self.get_status_title()

            self.menu.add(rumps.MenuItem(f"Last refreshed: {time_since_str} ago"))
            self.menu.add(rumps.MenuItem(f"Next refresh in: {time_until_str}"))
            self.menu.add(rumps.separator)
        else:
            self.title = "⏳"
            self.menu.add(rumps.MenuItem("Error: No data available"))
            self.menu.add(rumps.separator)

    def _add_status_menu(self) -> None:
        status = self.get_status()
        if status == "⏳":
            self.menu.add(rumps.MenuItem("Loading..."))
        elif status == "failures and running":
            self.menu.add(
                rumps.MenuItem("Open All Failed Repos", callback=self.open_failed_repos)
            )
            self.failing_repo_menu_items()
            self.menu.add(
                rumps.MenuItem(
                    "Open All Running Repos", callback=self.open_running_repos
                )
            )
            self.running_repo_menu_items()
        elif status == "failures":
            self.menu.add(
                rumps.MenuItem("Open All Failed Repos", callback=self.open_failed_repos)
            )
            self.failing_repo_menu_items()
        elif status == "running" or status == "running failure":
            self.menu.add(
                rumps.MenuItem(
                    "Open All Running Repos", callback=self.open_running_repos
                )
            )
            self.running_repo_menu_items()
        elif status == "healthy":
            self.menu.add(rumps.MenuItem("All Repos Healthy", callback=None))

    def _add_final_menu_items(self) -> None:
        self.menu.add(rumps.separator)
        self.menu.add(self.quit_menu_item)

    def get_status_title(self) -> str:
        if not self.workflow_info:
            return "⏳"

        # Normalize statuses by taking first word
        normalized_statuses = [repo.status.split()[0] for repo in self.workflow_info]

        if "failure" in normalized_statuses and "in_progress" in normalized_statuses:
            return "🟠"

        if "failure" in normalized_statuses:
            return "🔴"
        if "in_progress" in normalized_statuses or "running" in normalized_statuses:
            return "🟡"

        return "🟢"

    def get_status(self) -> str:
        if not self.workflow_info:
            return "⏳"

        normalized_statuses = [repo.status.split()[0] for repo in self.workflow_info]

        has_running_or_in_progress = (
            "in_progress" in normalized_statuses or "running" in normalized_statuses
        )
        has_failed = "failure" in normalized_statuses

        if has_running_or_in_progress and has_failed:
            return "failures and running"
        elif has_failed:
            return "failures"
        elif has_running_or_in_progress:
            return "running"
        else:
            return "healthy"

    def failing_repo_menu_items(self) -> None:
        repos = {
            repo.repo_name: repo.workflow_url
            for repo in self.workflow_info
            if repo.status.split()[0] == "failure"
        }
        for repo_name, workflow_url in repos.items():
            self.menu.add(
                rumps.MenuItem(
                    f"🔴 Failed: {repo_name}", callback=self.make_callback(workflow_url)
                )
            )

    def running_repo_menu_items(self) -> None:
        repos = {
            repo.repo_name: repo.workflow_url
            for repo in self.workflow_info
            if repo.status.split()[0] in ["in_progress", "running"]
        }
        for repo_name, workflow_url in repos.items():
            self.menu.add(
                rumps.MenuItem(
                    f"🟡 In Progress: {repo_name}",
                    callback=self.make_callback(workflow_url),
                )
            )

    def make_callback(self, url: str) -> Callable[[Any], None]:
        return lambda _: self.open_repo(url)

    def open_failed_repos(self, _: Any) -> None:
        failed_repos = {
            repo.repo_name: repo.workflow_url
            for repo in self.workflow_info
            if repo.status.split()[0] == "failure"
        }
        for _, workflow_url in failed_repos.items():
            webbrowser.open(workflow_url)

    def open_running_repos(self, _: Any) -> None:
        running_repos = {
            repo.repo_name: repo.workflow_url
            for repo in self.workflow_info
            if repo.status.split()[0] in ["in_progress", "running"]
        }
        for _, workflow_url in running_repos.items():
            webbrowser.open(workflow_url)

    def open_repo(self, url: str) -> None:
        webbrowser.open(url)

    def format_time_difference(self, time_diff: timedelta) -> str:
        total_seconds = int(time_diff.total_seconds())
        if total_seconds < 0:
            return "now"

        minutes = total_seconds // 60
        seconds = total_seconds % 60

        if minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

    def quit(self, _: Any) -> None:
        self.running = False
        rumps.quit_application()


if __name__ == "__main__":
    MyApp().run()
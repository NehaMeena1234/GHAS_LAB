#!/usr/bin/env python3
"""
config_loader.py — Reusable config parser for Workflow 2 Python scripts

Usage:
    from config_loader import load_config

    config = load_config("path/to/ghas-w2-config.yml")
    print(config.repo_owner)
    print(config.build_tool)
"""

import os
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML not installed. Run: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


class WorkflowConfig:
    """Workflow 2 configuration object with attribute access"""

    def __init__(self, config_dict):
        self._raw = config_dict
        self._parse(config_dict)

    def _parse(self, cfg):
        """Parse YAML config into attributes"""
        # Environment
        env = cfg.get('environment', {})
        self.repo_owner = env.get('repo_owner', '')
        self.repo_name = env.get('repo_name', '')
        self.service_name = env.get('service_name', '')
        self.repo_root = Path(env.get('repo_root', Path.cwd()))

        # Tools
        tools = cfg.get('tools', {})
        self.git_bash = tools.get('git_bash', 'bash')
        self.gh = tools.get('gh', 'gh')
        self.python = tools.get('python', 'python3')
        self.maven = tools.get('maven', 'mvn')
        self.gradle = tools.get('gradle', './gradlew')

        # Jira
        jira = cfg.get('jira', {})
        self.jira_site_url = jira.get('site_url', '')
        self.jira_project = jira.get('project_key', '')
        self.jira_labels = jira.get('labels', [])
        self.jira_base_label = self.jira_labels[0] if self.jira_labels else ''
        self.jira_open_statuses = jira.get('open_status_categories', ['To Do', 'In Progress'])
        self.jira_transition_done = jira.get('transition_done', 'Done')
        self.jira_transition_review = jira.get('transition_in_review', 'In Review')

        # Scripts
        scripts = cfg.get('scripts', {})
        self.jira_script = self.repo_root / scripts.get('jira_ticket_manager', '.github/scripts/jira_ticket_manager.py')
        self.config_validator = self.repo_root / scripts.get('config_validator', '.github/scripts/validate_config.py')

        # CSV
        csv_cfg = cfg.get('csv', {})
        self.csv_output_dir = Path(csv_cfg.get('output_dir', '.'))
        self.csv_filename_pattern = csv_cfg.get('filename_pattern', 'github_alerts_{service}_{timestamp}.csv')
        self.csv_glob_pattern = csv_cfg.get('glob_pattern', 'github_alerts_*.csv')

        # Workflow 2
        w2 = cfg.get('workflow2', {})
        self.build_tool = w2.get('build_tool', 'maven')
        self.maven_path = w2.get('maven_path', 'mvn')
        self.gradle_path = w2.get('gradle_path', './gradlew')
        self.test_command = w2.get('test_command')

        # Build performance
        self.build_cache = w2.get('build_cache', True)
        self.parallel_build = w2.get('parallel_build', True)
        self.offline_build = w2.get('offline_build', False)
        self.combine_compile_test = w2.get('combine_compile_test', True)

        # Start command with auto-detect
        self.start_command = w2.get('start_command')
        if not self.start_command:
            self.start_command = 'bootRun' if self.build_tool == 'gradle' else 'spring-boot:run'

        # Coverage report path with auto-detect
        self.coverage_report_path = w2.get('coverage_report_path')
        if not self.coverage_report_path:
            if self.build_tool == 'maven':
                self.coverage_report_path = 'target/site/jacoco/jacoco.xml'
            else:
                self.coverage_report_path = 'build/reports/jacoco/test/jacocoTestReport.xml'

        # Manifest path
        self.manifest_path = self.repo_root / w2.get('manifest_path', 'pom.xml')

        # Source root
        self.source_root = self.repo_root / w2.get('source_root', 'src/main/java')

        # Smoke check
        self.smoke_check_url = w2.get('smoke_check_url', 'http://localhost:8080')
        self.smoke_check_timeout = w2.get('smoke_check_timeout_seconds', 60)
        self.smoke_check_request_timeout = w2.get('smoke_check_request_timeout_seconds', 15)
        self.smoke_check_enabled = w2.get('smoke_check_enabled', True)
        self.smoke_check_poll_interval = w2.get('smoke_check_poll_interval_seconds', 5)

        # Auto-approval gates
        self.auto_approve_minor = w2.get('auto_approve_minor', False)
        self.auto_approve_critical = w2.get('auto_approve_critical', False)

        # API pagination
        self.dependabot_api_page_size = w2.get('dependabot_api_page_size', 100)

        # Runtime
        runtime = cfg.get('runtime', {})
        self.mysql_host = runtime.get('mysql_host', 'localhost')
        self.mysql_port = runtime.get('mysql_port', 3306)
        self.app_host = runtime.get('app_host', 'localhost')
        self.app_port = runtime.get('app_port', 8080)

        # Branch naming
        branch = cfg.get('branch', {})
        self.base_branch = branch.get('base_branch', 'main')
        self.branch_naming_single = branch.get('naming_single', '{jira_id}-GHAS-{primary_package}')
        self.branch_naming_multi = branch.get('naming_multi', '{jira_id}-GHAS-{primary_package}-and-{extra_count}-more')

        # Dependency groups
        self.dependency_groups = cfg.get('dependency_groups', [])

        # Retry limits
        retry = cfg.get('retry_limits', {})
        self.plan_revision_max = retry.get('plan_revision_max', 3)
        self.build_failure_max = retry.get('build_failure_max', 3)
        self.verify_fix_max = retry.get('verify_fix_max', 3)
        self.review_fix_max = retry.get('review_fix_max', 3)

    def get_branch_name(self, jira_id, primary_package, extra_count=0):
        """Generate branch name based on config template"""
        if extra_count > 0:
            template = self.branch_naming_multi
            return template.format(
                jira_id=jira_id,
                primary_package=primary_package.lower().replace('.', '-').replace(':', '-'),
                extra_count=extra_count
            )
        else:
            template = self.branch_naming_single
            return template.format(
                jira_id=jira_id,
                primary_package=primary_package.lower().replace('.', '-').replace(':', '-')
            )

    def get_build_command(self, phase='compile'):
        """Get build command based on tool and phase"""
        if self.build_tool == 'maven':
            if phase == 'compile':
                return f"{self.maven_path} clean compile -DskipTests"
            elif phase == 'test':
                if self.combine_compile_test:
                    return f"{self.maven_path} clean test"
                else:
                    return f"{self.maven_path} test"
            elif phase == 'package':
                return f"{self.maven_path} package -DskipTests"
            elif phase == 'dep-tree':
                return f"{self.maven_path} dependency:tree"
        else:  # gradle
            flags = []
            if self.build_cache:
                flags.append('--build-cache')
            if self.parallel_build:
                flags.append('--parallel')
            if self.offline_build:
                flags.append('--offline')

            flag_str = ' '.join(flags)

            if phase == 'compile':
                return f"{self.gradle_path} clean compileJava {flag_str}"
            elif phase == 'test':
                if self.combine_compile_test:
                    return f"{self.gradle_path} clean test {flag_str}"
                else:
                    return f"{self.gradle_path} test {flag_str}"
            elif phase == 'package':
                return f"{self.gradle_path} build -x test {flag_str}"
            elif phase == 'dep-tree':
                return f"{self.gradle_path} dependencies"

        return None

    def to_dict(self):
        """Convert config back to dictionary"""
        return self._raw


def load_config(config_path):
    """Load and parse Workflow 2 config file

    Args:
        config_path: Path to ghas-w2-config.yml

    Returns:
        WorkflowConfig object with all settings

    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid YAML
    """
    config_file = Path(config_path)

    if not config_file.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_file, 'r', encoding='utf-8') as f:
        cfg = yaml.safe_load(f)

    if not cfg:
        raise ValueError(f"Config file is empty: {config_path}")

    return WorkflowConfig(cfg)


# Example usage
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python config_loader.py <config.yml>")
        print("\nExample:")
        print("  python config_loader.py .claude/config/ghas-w2-config.yml")
        sys.exit(1)

    config = load_config(sys.argv[1])

    print("=== Workflow 2 Configuration ===")
    print(f"Repo: {config.repo_owner}/{config.repo_name}")
    print(f"Service: {config.service_name}")
    print(f"Build Tool: {config.build_tool}")
    print(f"Manifest: {config.manifest_path}")
    print(f"Source Root: {config.source_root}")
    print(f"Jira Project: {config.jira_project}")
    print(f"Base Branch: {config.base_branch}")
    print(f"\nRetry Limits:")
    print(f"  Plan Revision: {config.plan_revision_max}")
    print(f"  Build Failure: {config.build_failure_max}")
    print(f"  Verify Fix: {config.verify_fix_max}")
    print(f"  Review Fix: {config.review_fix_max}")

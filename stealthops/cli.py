import os
import sys
import asyncio
import logging
from typing import Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from stealthops import __version__
from stealthops.config import get_settings
from stealthops.logging_config import setup_logging
from stealthops.llm import get_llm_provider
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.io.target_adapter import RemoteTargetAdapter
from stealthops.io.hid import USBHIDCapabilityInspector, USBHIDInputAdapter
from stealthops.io.output import SerialCapabilityInspector, PhysicalSerialOutputAdapter
from stealthops.session.manager import SessionManager
from stealthops.agent.loop import AgentLoop
from stealthops.policy.validator import PolicyValidator, RiskLevel
from stealthops.benchmark.tasks import BENCHMARK_TASKS, get_task
from stealthops.benchmark.runner import BenchmarkRunner
from stealthops.benchmark.storage import ExperimentStorage
from stealthops.benchmark.report import BenchmarkReporter
from stealthops.doctor import SystemDoctor

app = typer.Typer(
    name="stealthops",
    help="StealthOps — An Externalized AI Operations Agent.",
    add_completion=False,
)
console = Console()


@app.callback(invoke_without_command=True)
def main_callback(ctx: typer.Context):
    """StealthOps — An Externalized AI Operations Agent."""
    setup_logging()
    if ctx.invoked_subcommand is None:
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                from stealthops.ui.app import StealthOpsApp
                tui_app = StealthOpsApp()
                tui_app.run()
            except ImportError as ex:
                console.print(f"[bold red]TUI Launch Error:[/bold red] Interactive TUI requires the optional TUI dependency.")
                console.print("Install with: [cyan]pip install stealthops[tui][/cyan] or [cyan]pip install textual[/cyan]")
                console.print("Run 'stealthops --help' to view available CLI commands.")
        else:
            console.print(ctx.get_help())


@app.command("status")
def status_cmd():
    """Display system environment, LLM configuration, and I/O capability status."""
    settings = get_settings()
    hid_inspector = USBHIDCapabilityInspector.inspect()
    serial_inspector = SerialCapabilityInspector.inspect()

    table = Table(title="StealthOps Status", show_header=True)
    table.add_column("Component", style="cyan", no_wrap=True)
    table.add_column("Status / Details", style="bold")

    table.add_row("Agent Version", __version__)
    table.add_row("LLM Provider", settings.llm_provider)
    table.add_row("LLM Model", settings.llm_model)

    key_status = "[green]CONFIGURED[/green]" if settings.llm_api_key else "[red]MISSING[/red]"
    table.add_row("LLM API Key", key_status)

    table.add_row("Agent Mode", f"[yellow]{settings.agent_mode}[/yellow]")
    table.add_row("Host OS", hid_inspector["system"]["os"])
    table.add_row("Is Android Host", "[green]YES[/green]" if hid_inspector["is_android"] else "[blue]NO (Linux/Windows)[/blue]")

    hid_style = "green" if "READY" in hid_inspector["status"] else "red"
    table.add_row("USB HID Input Capability", f"[{hid_style}]{hid_inspector['status']}[/{hid_style}]")

    serial_style = "green" if "READY" in serial_inspector["status"] else "red"
    table.add_row("Serial Return Channel (M4)", f"[{serial_style}]{serial_inspector['status']}[/{serial_style}]")

    console.print(table)


@app.command("config")
def config_cmd():
    """Display current active configuration settings."""
    settings = get_settings()

    table = Table(title="Active Configuration", show_header=True)
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="bold green")

    for field_name, value in settings.model_dump().items():
        if "api_key" in field_name:
            value = "CONFIGURED" if value else "NOT CONFIGURED"
        table.add_row(field_name.upper(), str(value))

    console.print(table)


@app.command("doctor")
def doctor_cmd():
    """Run comprehensive environment, root, USB ConfigFS, and dependency diagnostics (M8.2)."""
    console.print("[bold yellow]Running StealthOps System Doctor Diagnostics...[/bold yellow]\n")
    diag = SystemDoctor.run_diagnostics()

    # Section 1: Platform
    table_p = Table(title="Platform & Environment", show_header=True)
    table_p.add_column("Property", style="cyan")
    table_p.add_column("Status", style="bold")
    table_p.add_column("Details", style="white")
    for name, status, details in diag["platform"]:
        st_style = "green" if "PASS" in status else "yellow" if "WARN" in status else "red"
        table_p.add_row(name, f"[{st_style}]{status}[/{st_style}]", details)
    console.print(table_p)

    # Section 2: USB Gadget
    table_u = Table(title="USB Gadget & Hardware Nodes", show_header=True)
    table_u.add_column("Capability", style="cyan")
    table_u.add_column("Status", style="bold")
    table_u.add_column("Details", style="white")
    for name, status, details in diag["usb_gadget"]:
        st_style = "green" if "PASS" in status else "yellow" if "WARN" in status else "red"
        table_u.add_row(name, f"[{st_style}]{status}[/{st_style}]", details)
    console.print(table_u)

    # Section 3: Configuration
    table_c = Table(title="Agent Configuration", show_header=True)
    table_c.add_column("Setting", style="cyan")
    table_c.add_column("Status", style="bold")
    table_c.add_column("Details", style="white")
    for name, status, details in diag["config"]:
        st_style = "green" if "PASS" in status else "red"
        table_c.add_row(name, f"[{st_style}]{status}[/{st_style}]", details)
    console.print(table_c)

    # Remediation Suggestions
    if diag["remediations"]:
        console.print("\n[bold red]Remediation Recommendations:[/bold red]")
        for rem in diag["remediations"]:
            console.print(f"  • {rem}")
    else:
        console.print("\n[bold green]OVERALL SYSTEM STATUS: READY FOR OPERATIONAL DEPLOYMENT![/bold green]")


usb_app = typer.Typer(name="usb", help="Manage USB ConfigFS Composite Gadget (HID + CDC-ACM)")
app.add_typer(usb_app, name="usb")


@usb_app.command("setup")
def usb_setup_cmd():
    """Configure composite USB HID + CDC-ACM gadget interfaces via ConfigFS (M8.2)."""
    import subprocess
    script_path = "./scripts/setup_usb_gadget.sh"
    if not os.path.exists(script_path):
        console.print(f"[bold red]Error:[/bold red] Gadget setup script '{script_path}' not found.")
        sys.exit(1)

    console.print("[bold yellow]Executing Composite USB Gadget Setup...[/bold yellow]")
    res = subprocess.run(["bash", script_path], capture_output=False)
    if res.returncode != 0:
        console.print("[bold red]USB Gadget setup failed.[/bold red] Ensure script is executed with root privileges.")


@usb_app.command("teardown")
def usb_teardown_cmd():
    """Unbind and safely tear down ConfigFS USB gadget interfaces (M8.2)."""
    import subprocess
    script_path = "./scripts/teardown_usb_gadget.sh"
    if not os.path.exists(script_path):
        console.print(f"[bold red]Error:[/bold red] Gadget teardown script '{script_path}' not found.")
        sys.exit(1)

    console.print("[bold yellow]Tearing down USB Gadget...[/bold yellow]")
    res = subprocess.run(["bash", script_path], capture_output=False)
    if res.returncode == 0:
        console.print("[bold green]USB Gadget teardown successful.[/bold green]")


@usb_app.command("status")
def usb_status_cmd():
    """Inspect and report USB ConfigFS gadget interface & UDC binding status."""
    diag = SystemDoctor.run_diagnostics()
    table = Table(title="USB Gadget Hardware Status", show_header=True)
    table.add_column("Capability", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Details", style="white")

    for name, status, details in diag["usb_gadget"]:
        st_style = "green" if "PASS" in status else "red"
        table.add_row(name, f"[{st_style}]{status}[/{st_style}]", details)

    console.print(table)


@app.command("start")
def start_cmd():
    """Run system readiness check before starting agent operations (M8.2)."""
    console.print("[bold yellow]Starting StealthOps Operational Readiness Check...[/bold yellow]")
    diag = SystemDoctor.run_diagnostics()
    if diag["overall_ready"]:
        console.print("[bold green]STEALTHOPS SYSTEM READY FOR PHYSICAL OPERATIONAL DEPLOYMENT.[/bold green]")
        console.print("Run 'stealthops ask \"<objective>\"' to launch agent session.")
    else:
        console.print("[bold yellow]StealthOps System NOT READY. Run 'stealthops doctor' to view detailed recommendations.[/bold yellow]")


@app.command("setup")
def setup_cmd():
    """Initialize data directories and check system environment."""
    settings = get_settings()
    data_dir = settings.ensure_data_dir()
    console.print(f"[bold green][OK][/bold green] Data directory initialized at: [cyan]{data_dir.resolve()}[/cyan]")
    console.print(f"[bold green][OK][/bold green] Logs directory initialized at: [cyan]{(data_dir / 'logs').resolve()}[/cyan]")
    console.print(f"[bold green][OK][/bold green] Sessions database initialized at: [cyan]{(data_dir / 'sessions.db').resolve()}[/cyan]")


@app.command("test-llm")
def test_llm_cmd():
    """Test LLM API connectivity, authentication, and structured output parsing across active provider."""
    settings = get_settings()
    console.print(f"[bold yellow]Testing LLM Provider '{settings.llm_provider}' connection...[/bold yellow]")
    provider = get_llm_provider(settings)

    async def _run_test():
        try:
            res = await provider.test_connection()
            prov_name = res.get("provider", settings.llm_provider)
            category = res.get("endpoint_category", "LLM API Endpoint")
            key_st = res.get("key_status", "NOT CONFIGURED")
            model_name = res.get("model", settings.llm_model)
            latency = res.get("latency_ms", 0)

            if res["success"]:
                console.print(Panel(f"[bold green]LLM API Test SUCCESS![/bold green]\n\n"
                                    f"Provider:          {prov_name}\n"
                                    f"Model:             {model_name}\n"
                                    f"Endpoint Category: {category}\n"
                                    f"Authentication:    {key_st}\n"
                                    f"Structured Output: PASS\n"
                                    f"Latency:           {latency}ms\n\n"
                                    f"Parsed Action Output:\n{res['parsed_action']}", title="Multi-Provider LLM Test Results"))
            else:
                console.print(Panel(f"[bold red]LLM API Test FAILED[/bold red]\n\n"
                                    f"Provider:          {prov_name}\n"
                                    f"Model:             {model_name}\n"
                                    f"Endpoint Category: {category}\n"
                                    f"Authentication:    {key_st}\n"
                                    f"Structured Output: FAIL\n"
                                    f"Error:             {res.get('error', 'Unknown Error')}", title="Multi-Provider LLM Test Error"))
        finally:
            await provider.close()

    asyncio.run(_run_test())


@app.command("test-usb")
def test_usb_cmd():
    """Inspect and report host USB gadget capabilities (M3 Audit)."""
    console.print("[bold yellow]Inspecting USB HID & Gadget Capabilities...[/bold yellow]")
    inspector = USBHIDCapabilityInspector.inspect()

    table = Table(title="USB Capability Audit (M3)", show_header=True)
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="bold")

    table.add_row("Host OS", inspector["system"]["os"])
    table.add_row("Kernel Release", inspector["system"]["release"])
    table.add_row("Android Environment", str(inspector["is_android"]))
    table.add_row("Root Privileges", "[green]YES[/green]" if inspector["has_root"] else "[yellow]NO[/yellow]")
    table.add_row("ConfigFS Gadget Support", str(inspector["configfs_support"]))
    table.add_row("UDC Controllers", ", ".join(inspector["udc_controllers"]) if inspector["udc_controllers"] else "None")
    table.add_row("HID Device Nodes", ", ".join(inspector["available_hid_nodes"]) if inspector["available_hid_nodes"] else "None")

    status_color = "green" if "READY" in inspector["status"] else "yellow" if "CONFIG" in inspector["status"] else "red"
    table.add_row("Overall M3 Status", f"[{status_color}]{inspector['status']}[/{status_color}]")
    table.add_row("Status Reason", inspector["reason"])

    console.print(table)


@app.command("test-output")
def test_output_cmd():
    """Inspect and report physical serial return channel capabilities (M4 Audit)."""
    console.print("[bold yellow]Inspecting Serial Return Channel Capabilities...[/bold yellow]")
    inspector = SerialCapabilityInspector.inspect()

    table = Table(title="Serial Return Channel Audit (M4)", show_header=True)
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="bold")

    table.add_row("Host OS", inspector["system"]["os"])
    table.add_row("Serial Device Nodes", ", ".join(inspector["available_serial_nodes"]) if inspector["available_serial_nodes"] else "None")

    status_color = "green" if "READY" in inspector["status"] else "yellow" if "CONFIG" in inspector["status"] else "red"
    table.add_row("Overall M4 Status", f"[{status_color}]{inspector['status']}[/{status_color}]")
    table.add_row("Status Reason", inspector["reason"])

    console.print(table)


@app.command("usb-test")
def usb_test_cmd(
    text: str = typer.Argument("echo STEALTHOPS_TEST", help="Safe test string/command to send via physical USB HID"),
    device: str = typer.Option("/dev/hidg0", "--device", "-d", help="HID device node path"),
    batch: int = typer.Option(1, "--batch", "-b", help="Number of sequential transmission iterations (e.g. 10 or 50)"),
):
    """Physically transmit a safe test string to connected target PC via USB HID (M3)."""
    # Safety Check: Restrict usb-test to safe test commands
    allowed_safe_prefixes = ("echo", "printf", "pwd", "whoami", "id")
    text_clean = text.strip()

    if not any(text_clean.startswith(prefix) for prefix in allowed_safe_prefixes):
        console.print(f"[bold red]SAFETY BLOCK:[/bold red] 'usb-test' is restricted to safe test commands ({', '.join(allowed_safe_prefixes)}).")
        sys.exit(1)

    console.print(f"[bold yellow]Transmitting HID Keystrokes to Target...[/bold yellow]")
    console.print(f"[bold]Target Text:[/bold] [cyan]{text_clean}[/cyan]")
    console.print(f"[bold]HID Device Node:[/bold] [cyan]{device}[/cyan]")
    console.print(f"[bold]Iterations:[/bold] [cyan]{batch}[/cyan]\n")

    adapter = USBHIDInputAdapter(device_node=device)

    async def _run_transmission():
        import time
        connected = await adapter.connect()
        if not connected:
            inspector = USBHIDCapabilityInspector.inspect()
            console.print(Panel(
                f"[bold red]USB HID Connection Failed[/bold red]\n\n"
                f"Device Node: {device}\n"
                f"Host OS: {inspector['system']['os']}\n"
                f"Status: {inspector['status']}\n"
                f"Reason: {inspector['reason']}",
                title="M3 Transmission Error"
            ))
            return

        latencies = []
        success_count = 0

        try:
            for i in range(1, batch + 1):
                iteration_text = f"{text_clean}_{i:02d}" if batch > 1 and "echo" in text_clean else text_clean
                start_t = time.time()

                try:
                    await adapter.send_text(iteration_text)
                    await adapter.press_enter()
                    elapsed_ms = int((time.time() - start_t) * 1000)
                    latencies.append(elapsed_ms)
                    success_count += 1
                    if batch > 1:
                        console.print(f"[{i}/{batch}] Transmitted: [cyan]{iteration_text}[/cyan] ({elapsed_ms}ms)")
                except Exception as ex:
                    console.print(f"[bold red][{i}/{batch}] Transmission failed:[/bold red] {ex}")

            avg_lat = int(sum(latencies) / len(latencies)) if latencies else 0
            min_lat = min(latencies) if latencies else 0
            max_lat = max(latencies) if latencies else 0

            console.print(Panel(
                f"[bold green]Physical USB HID Transmission Audit Completed![/bold green]\n\n"
                f"Iterations Attempted: {batch}\n"
                f"Successful Transmissions: {success_count}/{batch}\n"
                f"Min Latency: {min_lat}ms\n"
                f"Max Latency: {max_lat}ms\n"
                f"Avg Latency: {avg_lat}ms\n"
                f"Status: {'SUCCESS' if success_count == batch else 'PARTIAL_FAILURE'}",
                title="M3 Batch Keystroke Result"
            ))
        finally:
            await adapter.disconnect()

    asyncio.run(_run_transmission())


@app.command("test-bidirectional")
def test_bidirectional_cmd(
    hid_device: str = typer.Option("/dev/hidg0", "--hid", "-h", help="HID device node path"),
    serial_device: str = typer.Option("/dev/ttyGS0", "--serial", "-s", help="Serial return channel node path"),
):
    """Run bidirectional physical ping-pong test: Phone -> USB HID -> Target -> USB Serial -> Phone (M4)."""
    console.print("[bold yellow]Starting Physical Bidirectional Ping-Pong Test (M4)...[/bold yellow]")
    console.print(f"HID Device Node: [cyan]{hid_device}[/cyan]")
    console.print(f"Serial Node:     [cyan]{serial_device}[/cyan]\n")

    input_adapter = USBHIDInputAdapter(device_node=hid_device)
    output_adapter = PhysicalSerialOutputAdapter(device_node=serial_device)

    async def _run_ping_pong():
        import time
        start_t = time.time()

        input_ok = await input_adapter.connect()
        output_ok = await output_adapter.connect()

        if not input_ok or not output_ok:
            console.print(Panel(
                f"[bold red]Bidirectional Setup Failed[/bold red]\n\n"
                f"HID Input Adapter Connected: {input_ok}\n"
                f"Serial Output Adapter Connected: {output_ok}",
                title="M4 Setup Error"
            ))
            return

        try:
            # Step 1: Send ping command over HID keyboard: echo STEALTHOPS_PONG > /dev/ttyACM0
            ping_cmd = "echo STEALTHOPS_PONG > /dev/ttyACM0"
            console.print(f"Transmitting over USB HID: [cyan]{ping_cmd}[/cyan]")
            await input_adapter.send_text(ping_cmd)
            await input_adapter.press_enter()

            # Step 2: Listen for response on serial return node /dev/ttyGS0
            console.print(f"Listening for response on serial node [cyan]{serial_device}[/cyan]...")
            response = await output_adapter.read_ping_response(timeout_s=5.0)

            roundtrip_ms = int((time.time() - start_t) * 1000)

            if "STEALTHOPS_PONG" in response or "StealthOps_PONG" in response:
                console.print(Panel(
                    f"[bold green]PHYSICAL BIDIRECTIONAL PING-PONG SUCCESS![/bold green]\n\n"
                    f"Outbound (Phone -> Target): STEALTHOPS_PING via HID ({hid_device})\n"
                    f"Inbound  (Target -> Phone): {response} via Serial ({serial_device})\n"
                    f"Roundtrip Latency: {roundtrip_ms}ms",
                    title="M4 Bidirectional Verification"
                ))
            else:
                console.print(Panel(
                    f"[bold red]Physical Ping-Pong Failed[/bold red]\n\n"
                    f"Response Received: '{response}' (expected 'STEALTHOPS_PONG')\n"
                    f"Roundtrip Latency: {roundtrip_ms}ms",
                    title="M4 Error"
                ))
        finally:
            await input_adapter.disconnect()
            await output_adapter.disconnect()

    asyncio.run(_run_ping_pong())


@app.command("test-output-cmd")
def test_output_cmd_runner(
    command: str = typer.Argument("echo STEALTHOPS_STDOUT_TEST", help="Command to execute on physical target"),
    hid_device: str = typer.Option("/dev/hidg0", "--hid", "-h", help="HID device node path"),
    serial_device: str = typer.Option("/dev/ttyGS0", "--serial", "-s", help="Serial return node path"),
    target_serial: str = typer.Option("/dev/ttyACM0", "--target-serial", "-t", help="Target PC serial node path"),
):
    """Physically execute command on target PC via USB HID and capture return output + exit code over USB Serial (M4)."""
    # Safety Check: Restrict to safe commands
    allowed_safe_prefixes = ("echo", "printf", "pwd", "whoami", "id", "uname", "df", "sh", "exit")
    cmd_clean = command.strip()

    if not any(cmd_clean.startswith(prefix) for prefix in allowed_safe_prefixes):
        console.print(f"[bold red]SAFETY BLOCK:[/bold red] 'test-output-cmd' restricted to safe commands ({', '.join(allowed_safe_prefixes)}).")
        sys.exit(1)

    import uuid
    command_id = f"cmd-{uuid.uuid4().hex[:6]}"

    wrapped_cmd = LinuxAdapter.wrap_target_command(command_id, cmd_clean, serial_node=target_serial)

    console.print(f"[bold yellow]Executing Target Command (M4 Physical Verification)...[/bold yellow]")
    console.print(f"[bold]Command ID:[/bold]  [cyan]{command_id}[/cyan]")
    console.print(f"[bold]Target Cmd:[/bold]  [cyan]{cmd_clean}[/cyan]")
    console.print(f"[bold]Wrapped HID:[/bold] [dim]{wrapped_cmd}[/dim]\n")

    input_adapter = USBHIDInputAdapter(device_node=hid_device)
    output_adapter = PhysicalSerialOutputAdapter(device_node=serial_device)

    async def _run_physical_output():
        import time
        start_t = time.time()

        if not await input_adapter.connect() or not await output_adapter.connect():
            console.print("[bold red]Failed to connect to physical USB HID or Serial nodes.[/bold red]")
            return

        try:
            # 1. Send wrapped redirection command via HID Keyboard
            await input_adapter.send_text(wrapped_cmd)
            await input_adapter.press_enter()

            # 2. Capture output stream until EOF delimiter matched
            stdout, stderr, exit_code = await output_adapter.capture(command_id, timeout_s=10.0)
            elapsed_ms = int((time.time() - start_t) * 1000)

            console.print(Panel(
                f"[bold green]PHYSICAL COMMAND OUTPUT CAPTURED![/bold green]\n\n"
                f"Command ID: [cyan]{command_id}[/cyan]\n"
                f"Exit Code:  [bold yellow]{exit_code}[/bold yellow]\n"
                f"Latency:    {elapsed_ms}ms\n"
                f"Captured Combined Output ({len(stdout)} bytes):\n"
                f"[cyan]{stdout}[/cyan]",
                title="M4 Output Acquisition Result"
            ))
        finally:
            await input_adapter.disconnect()
            await output_adapter.disconnect()

    asyncio.run(_run_physical_output())


@app.command("ask")
def ask_cmd(
    objective: str = typer.Argument(..., help="Operational objective for the agent"),
    mock: bool = typer.Option(True, "--mock", "-m", help="Use LocalMockAdapter for software testing"),
    dry_run: bool = typer.Option(False, "--dry-run", "-d", help="Propose actions without target execution"),
    mode: Optional[str] = typer.Option(None, "--mode", "-M", help="Override agent mode (read_only, approval, autonomous)"),
    approval: Optional[str] = typer.Option(None, "--approval", "-a", help="Approval mode: always, risky, auto"),
    hid_device: str = typer.Option("/dev/hidg0", "--hid", "-h", help="HID device node path"),
    serial_device: str = typer.Option("/dev/ttyGS0", "--serial", "-s", help="Serial return node path"),
    target_serial: str = typer.Option("/dev/ttyACM0", "--target-serial", "-t", help="Target PC serial node path"),
):
    """Run autonomous agent loop to solve a target objective."""
    console.print(f"[bold green]Starting StealthOps Agent Loop (M5 Loop)...[/bold green]")
    console.print(f"[bold]Objective:[/bold] {objective}")
    console.print(f"[bold]LLM Provider:[/bold] {get_settings().llm_provider}")
    console.print(f"[bold]Mode:[/bold] {mode or get_settings().agent_mode}")
    console.print(f"[bold]Approval Gate:[/bold] [yellow]{approval or get_settings().approval_mode}[/yellow]")
    console.print(f"[bold]Target Adapter:[/bold] {'LocalMockAdapter (DEV/MOCK)' if mock else 'RemoteTargetAdapter (PHYSICAL USB)'}\n")

    llm = get_llm_provider()

    if mock:
        target = LocalMockAdapter()
    else:
        input_adapter = USBHIDInputAdapter(device_node=hid_device)
        output_adapter = PhysicalSerialOutputAdapter(device_node=serial_device)
        target = RemoteTargetAdapter(
            input_adapter=input_adapter,
            output_adapter=output_adapter,
            target_serial_node=target_serial,
        )

    loop = AgentLoop(
        objective=objective,
        llm_provider=llm,
        target_adapter=target,
        dry_run=dry_run,
        mode=mode,
        approval_mode=approval,
    )

    async def _run_loop():
        try:
            result = await loop.run()
            console.print("\n" + "=" * 50)
            if result["status"] == "COMPLETED":
                console.print(f"[bold green]TASK COMPLETED SUCCESS[/bold green]")
                console.print(f"Message: {result['message']}")
            else:
                console.print(f"[bold yellow]Task Ended with Status: {result['status']}[/bold yellow]")
                console.print(f"Message: {result['message']}")
            console.print(f"Total Commands: {result['command_count']}, LLM Calls: {result['llm_call_count']}")
        finally:
            await llm.close()

    asyncio.run(_run_loop())


@app.command("session")
def session_cmd():
    """List recent agent execution sessions."""
    mgr = SessionManager()
    sessions = mgr.get_recent_sessions(limit=10)

    table = Table(title="Recent Agent Sessions", show_header=True)
    table.add_column("Session ID", style="cyan")
    table.add_column("Objective", style="white")
    table.add_column("Mode", style="yellow")
    table.add_column("Status", style="bold")
    table.add_column("Created At", style="dim")

    for s in sessions:
        table.add_row(
            s.session_id,
            s.objective[:40] + "..." if len(s.objective) > 40 else s.objective,
            s.mode,
            s.status,
            s.created_at[:19],
        )

    console.print(table)


# Benchmark Subcommand Group (M6)
benchmark_app = typer.Typer(name="benchmark", help="Diagnostic Benchmark & Evaluation Suite (M6)")
app.add_typer(benchmark_app, name="benchmark")


@benchmark_app.command("list")
def benchmark_list_cmd():
    """List all 10 deterministic diagnostic benchmark tasks."""
    table = Table(title="Diagnostic Benchmark Suite Tasks (M6)", show_header=True)
    table.add_column("Task ID", style="cyan", no_wrap=True)
    table.add_column("Task Name", style="bold")
    table.add_column("Objective", style="white")
    table.add_column("Baseline Cmd", style="dim")

    for t in BENCHMARK_TASKS:
        table.add_row(
            t.task_id,
            t.name,
            t.objective,
            "; ".join(t.baseline_commands),
        )

    console.print(table)


@benchmark_app.command("run")
def benchmark_run_task_cmd(
    task_id: str = typer.Argument(..., help="Task ID to execute (e.g. TASK-01)"),
    physical: bool = typer.Option(False, "--physical", "-p", help="Use physical hardware USB adapter"),
    baseline: bool = typer.Option(False, "--baseline", "-b", help="Run static command baseline without LLM"),
    runs: int = typer.Option(1, "--runs", "-r", help="Number of test iterations"),
):
    """Run a specific diagnostic benchmark task."""
    task = get_task(task_id)
    if not task:
        console.print(f"[bold red]Error:[/bold red] Task '{task_id}' not found. Use 'stealthops benchmark list' to view available tasks.")
        sys.exit(1)

    runner = BenchmarkRunner()

    async def _run():
        exp_data = await runner.run_suite(tasks=[task], runs=runs, physical=physical, is_baseline=baseline)
        BenchmarkReporter.render_summary_report(exp_data)

    asyncio.run(_run())


@benchmark_app.command("run-all")
def benchmark_run_all_cmd(
    physical: bool = typer.Option(False, "--physical", "-p", help="Use physical hardware USB adapter"),
    baseline: bool = typer.Option(False, "--baseline", "-b", help="Run static command baseline without LLM"),
    runs: int = typer.Option(1, "--runs", "-r", help="Number of test iterations for each task"),
):
    """Run the entire 10-task diagnostic benchmark suite."""
    console.print(f"[bold yellow]Starting Benchmark Evaluation (runs={runs}, physical={physical}, baseline={baseline})...[/bold yellow]\n")
    runner = BenchmarkRunner()

    async def _run():
        exp_data = await runner.run_suite(tasks=BENCHMARK_TASKS, runs=runs, physical=physical, is_baseline=baseline)
        BenchmarkReporter.render_summary_report(exp_data)

    asyncio.run(_run())


@benchmark_app.command("report")
def benchmark_report_cmd(
    experiment_id: Optional[str] = typer.Argument(None, help="Experiment ID to report (defaults to latest)"),
):
    """Generate summary evaluation report for an experiment session."""
    storage = ExperimentStorage()
    if not experiment_id:
        exps = storage.list_experiments()
        if not exps:
            console.print("[bold red]No benchmark experiments found.[/bold red] Run 'stealthops benchmark run-all' first.")
            return
        experiment_id = exps[0]["experiment_id"]

    exp_data = storage.load_experiment(experiment_id)
    if not exp_data:
        console.print(f"[bold red]Experiment '{experiment_id}' not found.[/bold red]")
        sys.exit(1)

    BenchmarkReporter.render_summary_report(exp_data)


@benchmark_app.command("results")
def benchmark_results_cmd():
    """List completed benchmark experiment runs."""
    BenchmarkReporter.render_experiments_list()


if __name__ == "__main__":
    app()

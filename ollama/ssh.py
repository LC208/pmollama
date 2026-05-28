"""Обёртка над paramiko для выполнения команд на дедике."""
import paramiko
import billmgr.logger as logging

logger = logging.get_logger("pmollama")


class SSHClient:
    def __init__(self, host: str, user: str, password: str, port: int = 22):
        self.host     = host
        self.user     = user
        self.password = password
        self.port     = port

    def check_conn(self) -> bool:
        """Проверяет доступность SSH-соединения."""
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                hostname=self.host,
                username=self.user,
                password=self.password,
                port=self.port,
                timeout=10,
            )
            return True
        except Exception as e:
            logger.warning("check_conn failed host=%s: %s", self.host, e)
            return False
        finally:
            client.close()

    def run(self, command: str, raise_on_error: bool = True) -> tuple:
        """
        Выполняет команду на удалённом сервере.
        Возвращает (stdout, stderr, exit_code).
        """
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                hostname=self.host,
                username=self.user,
                password=self.password,
                port=self.port,
                timeout=30,
            )
            _, stdout, stderr = client.exec_command(command, timeout=60)
            exit_code = stdout.channel.recv_exit_status()
            out = stdout.read().decode("utf-8", errors="replace").strip()
            err = stderr.read().decode("utf-8", errors="replace").strip()
            logger.info("ssh [%s] exit=%d", command[:80], exit_code)
            if err:
                logger.warning("stderr: %s", err[:200])
            if raise_on_error and exit_code != 0:
                raise RuntimeError(f"exit={exit_code} stderr={err[:200]}")
            return out, err, exit_code
        finally:
            client.close()


def get_ssh(item: int) -> SSHClient:
    """Создаёт SSHClient по параметрам обработчика услуги."""
    import billmgr.misc as misc
    module_id = misc.get_item_processingmodule(item)
    params    = misc.get_module_params(module_id)
    return SSHClient(
        host=params["ssh_host"],
        user=params["ssh_user"],
        password=params["ssh_password"],
    )


def get_ssh_from_module(module: int) -> SSHClient:
    """Создаёт SSHClient по ID обработчика (для stat/check_connection)."""
    import billmgr.misc as misc
    params = misc.get_module_params(module)
    return SSHClient(
        host=params["ssh_host"],
        user=params["ssh_user"],
        password=params["ssh_password"],
    )

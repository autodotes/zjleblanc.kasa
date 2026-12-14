# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import os

from ansible.plugins.action import ActionBase

# Module parameter -> controller environment variable
CREDENTIAL_ENV_VARS = (
    ('username', 'KASA_USERNAME'),
    ('password', 'KASA_PASSWORD'),
)


class KasaActionModule(ActionBase):
    """Fill in Kasa credentials from the controller environment.

    Credentials injected as environment variables (for example by an
    Automation Controller credential) only exist on the controller / execution
    environment, not on the managed host where the module runs. This action
    passes them through as module arguments when the task did not set them.

    Precedence: task parameters > controller env vars > managed host env vars.
    """

    _supports_check_mode = True
    _supports_async = True

    def run(self, tmp=None, task_vars=None):
        result = super(KasaActionModule, self).run(tmp, task_vars)
        del tmp

        module_args = self._task.args.copy()
        for param, env_var in CREDENTIAL_ENV_VARS:
            if module_args.get(param) is None and os.environ.get(env_var):
                module_args[param] = os.environ[env_var]

        wrap_async = self._task.async_val and not self._connection.has_native_async
        result.update(self._execute_module(
            module_name=self._task.resolved_action,
            module_args=module_args,
            task_vars=task_vars,
            wrap_async=wrap_async,
        ))
        return result

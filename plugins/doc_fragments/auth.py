# Copyright: (c) 2022, Zach LeBlanc <zjleblanc3@gmail.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type


class ModuleDocFragment(object):

    DOCUMENTATION = r'''
options:
    username:
        description:
            - TP-Link cloud account username (email) used to authenticate with newer devices
              (KLAP/AES encrypted protocols, e.g. Tapo and recent Kasa firmware).
            - If not set, the value of the E(KASA_USERNAME) environment variable is used.
              The variable is read from the controller first (for example, as injected by an
              Automation Controller credential), then from the managed host.
            - Must be specified together with O(password).
        required: false
        type: str
    password:
        description:
            - TP-Link cloud account password.
            - If not set, the value of the E(KASA_PASSWORD) environment variable is used.
              The variable is read from the controller first, then from the managed host.
            - Must be specified together with O(username).
        required: false
        type: str
requirements:
    - python >= 3.11
    - python-kasa >= 0.13.0
'''

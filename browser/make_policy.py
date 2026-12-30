# SPDX-License-Identifier: BSD-2-Clause
"""Writes the polkit files. One polkit action per helper action, told apart by the helper's first argument."""
import json, re


EDGE_HELPER = "/usr/local/libexec/pangeahillsbsd/pangeahills-%s-root"
# Starting the browser and bringing it up to date need no password from the person at this computer's own screen: both do one fixed thing,
# behind the fences of pangeahills_edge.py, and a browser that asked for a password at every start would not be used. Over ssh they ask.
EDGE_ASKS = {"start": ("Start Microsoft Edge in its own room", "yes"), "update": ("Bring Microsoft Edge in its own room up to date", "yes"),
             "try": ("Run a test script in the Edge room", "auth_admin_keep"), "trace": ("Start Microsoft Edge once and write down what it does", "auth_admin_keep")}


def edge_policy(key="edge", full="Microsoft Edge", name="Edge"):
    """For the other browser kept the same way (Google Chrome): the same four, under its own names."""
    actions = "".join("""  <action id="org.pangeahillsbsd.%s.%s">
    <description>%s</description>
    <message>PangeaHillsBSD: %s.</message>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>%s</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">%s</annotate>
    <annotate key="org.freedesktop.policykit.exec.argv1">%s</annotate>
  </action>
""" % (key, does, words, words[0].lower() + words[1:], active, EDGE_HELPER % key, does) for does, (words, active) in
                      ((d, (t.replace("Microsoft Edge", full).replace("Edge", name), a)) for d, (t, a) in EDGE_ASKS.items()))
    return """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>PangeaHillsBSD</vendor>
%s</policyconfig>
""" % actions



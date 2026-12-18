/*
 * three-ps-lcca-core.js: JavaScript API of the 3psLCCA engine in the browser.
 *
 * web/build.py puts this file at the end of the shipped three-ps-lcca-core.js, after the Brython
 * runtime, the stdlib modules and the engine. A page loads only that one file:
 *
 *   <script defer src="three-ps-lcca-core.js"></script>
 *
 *   await threePsLcca.ready;
 *   const output = threePsLcca.run(input, wpi);   // wpi can be null in global mode
 *   // output = {success, errors, result, warnings}, the same as Python's run_full_lcc_analysis
 *   threePsLcca.run(input, wpi, true, true)       // with cash_flow and clash detection
 *   const suggestions = threePsLcca.suggestions();
 *   threePsLcca.version                           // for example "1.4.0"
 *
 * A bad input comes back in output.errors. run() and suggestions() throw an Error only when
 * the engine cannot be called at all.
 */
(function () {
  "use strict";

  // Runs in Brython: starts the engine and gives two functions to JavaScript.
  // Values cross between JavaScript and Python as JSON text, so Python's json rules apply
  // (for example a float dictionary key 1.0 becomes "1.0").
  const BRIDGE_SOURCE = [
    "import json",
    "from browser import window",
    "",
    "def call_engine(engine_function, call_arguments_json):",
    "    try:",
    "        call_arguments = json.loads(call_arguments_json)",
    "        result = engine_function(*call_arguments)",
    "        return json.dumps({'ok': True, 'result': result}, allow_nan=False)",
    "    except Exception as error:",
    "        return json.dumps({'ok': False, 'error': type(error).__name__ + ': ' + str(error)})",
    "",
    "try:",
    "    import three_ps_lcca_core",
    "    from three_ps_lcca_core import run_full_lcc_analysis, get_IRC_standard_suggestions",
    "",
    "    def run_bridge(call_arguments_json):",
    "        return call_engine(run_full_lcc_analysis, call_arguments_json)",
    "",
    "    def suggestions_bridge(call_arguments_json):",
    "        return call_engine(get_IRC_standard_suggestions, call_arguments_json)",
    "",
    "    window.threePsLcca._attach(run_bridge, suggestions_bridge, three_ps_lcca_core.__version__)",
    "except Exception as error:",
    "    window.threePsLcca._fail(type(error).__name__ + ': ' + str(error))",
  ].join("\n");

  let bridge = null;
  let resolveReady = null;
  let rejectReady = null;
  const ready = new Promise(function (resolve, reject) {
    resolveReady = resolve;
    rejectReady = reject;
  });

  function callBridge(bridgeName, callArguments) {
    if (bridge === null) {
      throw new Error("threePsLcca is not ready. Wait for threePsLcca.ready first.");
    }
    const replyText = bridge[bridgeName](JSON.stringify(callArguments));
    const reply = JSON.parse(replyText);
    if (!reply.ok) {
      throw new Error(reply.error);
    }
    return reply.result;
  }

  const api = {
    ready: ready,
    version: null,
    run: function (input, wpi, cashFlow, detectClashes) {
      const wpiOrNull = wpi === undefined ? null : wpi;
      // Same defaults as Python: no cash_flow, no clash detection
      return callBridge("run", [input, wpiOrNull, cashFlow === true, detectClashes === true]);
    },
    suggestions: function () {
      return callBridge("suggestions", []);
    },
    // Called once by the bridge source above
    _attach: function (runBridge, suggestionsBridge, version) {
      bridge = { run: runBridge, suggestions: suggestionsBridge };
      api.version = version;
      resolveReady(api);
    },
    _fail: function (message) {
      rejectReady(new Error("The 3psLCCA engine did not start. " + message));
    },
  };
  window.threePsLcca = api;

  // Brython starts on DOMContentLoaded and then runs every text/python script, also one added here.
  // After DOMContentLoaded that start does not occur, so run the bridge now.
  if (document.readyState !== "loading") {
    __BRYTHON__.runPythonSource(BRIDGE_SOURCE, "three_ps_lcca_core_api");
    return;
  }
  const script = document.createElement("script");
  script.type = "text/python";
  script.id = "three_ps_lcca_core_api";
  script.textContent = BRIDGE_SOURCE;
  document.head.appendChild(script);
})();

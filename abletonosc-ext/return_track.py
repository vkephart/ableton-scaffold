import Live
from typing import Tuple, Any, Callable
from .handler import AbletonOSCHandler

class ReturnTrackHandler(AbletonOSCHandler):
    """
    Access to return tracks.

    Stock AbletonOSC cannot see return tracks at all. song.py exposes only
    create_return_track and delete_return_track, and return tracks do not appear
    in song.tracks, so /live/song/get/track_names and every track-scoped handler
    skip them entirely, leaving a session's return tracks undocumentable and their
    devices unsettable.

    The writers are set/device/parameter/value, which writes one device parameter
    and replies with the value the device then displays; set/name; and
    /live/browser/load, which puts one browser item on a track or a return.
    Nothing here can add or remove a return; stock song.py does that.
    """

    def __init__(self, manager):
        super().__init__(manager)
        self.class_identifier = "return"

    def init_api(self):
        def create_return_callback(func: Callable, *args):
            """
            Wraps a callback that expects (return_index, *rest) and resolves the
            Return track before calling func. Mirrors create_track_callback in
            track.py, including echoing the index back at the head of the reply.
            """
            def return_callback(params: Tuple[Any]):
                return_index = int(params[0])
                returns = self.song.return_tracks
                if return_index < 0 or return_index >= len(returns):
                    self.logger.warning("Return index %d out of range (%d returns)" %
                                        (return_index, len(returns)))
                    return (return_index,)
                rv = func(returns[return_index], *args, tuple(params[1:]))
                if rv is not None:
                    return (return_index, *rv)
            return return_callback

        def return_get_num_returns(params: Tuple[Any] = ()) -> Tuple:
            return (len(self.song.return_tracks),)

        def return_get_names(params: Tuple[Any] = ()) -> Tuple:
            return tuple(rt.name for rt in self.song.return_tracks)

        def return_get_device_names(return_track, params: Tuple[Any] = ()) -> Tuple:
            return tuple(device.name for device in return_track.devices)

        def return_get_device_class_names(return_track, params: Tuple[Any] = ()) -> Tuple:
            return tuple(device.class_name for device in return_track.devices)

        def return_get_num_devices(return_track, params: Tuple[Any] = ()) -> Tuple:
            return (len(return_track.devices),)

        def return_get_mixer(return_track, params: Tuple[Any] = ()) -> Tuple:
            mixer = return_track.mixer_device
            return (mixer.volume.value, mixer.panning.value, int(return_track.mute))

        def return_get_device_parameter_names(return_track, params: Tuple[Any] = ()) -> Tuple:
            device_index = int(params[0])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            return (device_index, *[p.name for p in device.parameters])

        def return_get_device_parameter_values(return_track, params: Tuple[Any] = ()) -> Tuple:
            device_index = int(params[0])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            return (device_index, *[p.value for p in device.parameters])

        def return_get_device_parameter_min(return_track, params: Tuple[Any] = ()) -> Tuple:
            device_index = int(params[0])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            return (device_index, *[p.min for p in device.parameters])

        def return_get_device_parameter_max(return_track, params: Tuple[Any] = ()) -> Tuple:
            device_index = int(params[0])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            return (device_index, *[p.max for p in device.parameters])

        def return_set_device_parameter_value(return_track, params: Tuple[Any] = ()) -> Tuple:
            #--------------------------------------------------------------------------------
            # The one writer in this module. Takes a raw Live API value, never UI units,
            # because raw scales are per-parameter and no conversion table is trustworthy.
            # Replies with the value read back and the device's display string, so the
            # caller verifies in the same round trip. Out-of-range values are refused
            # rather than clamped: Live clamps silently, which hides a wrong scale.
            #--------------------------------------------------------------------------------
            device_index, param_index = int(params[0]), int(params[1])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            if param_index < 0 or param_index >= len(device.parameters):
                return ()
            param = device.parameters[param_index]
            value = float(params[2])
            if value < param.min or value > param.max:
                self.logger.warning("Return device parameter %s: %s outside [%s, %s], refused" %
                                    (param.name, value, param.min, param.max))
                return (device_index, param_index, param.value,
                        param.str_for_value(param.value), "refused")
            param.value = value
            return (device_index, param_index, param.value,
                    param.str_for_value(param.value), "ok")

        def return_get_device_parameter_value_string(return_track, params: Tuple[Any] = ()) -> Tuple:
            #--------------------------------------------------------------------------------
            # str_for_value gives the plugin's own display string, which is the only
            # trustworthy source of real UI units. Raw values use per-parameter scales.
            #--------------------------------------------------------------------------------
            device_index, param_index = int(params[0]), int(params[1])
            if device_index < 0 or device_index >= len(return_track.devices):
                return ()
            device = return_track.devices[device_index]
            if param_index < 0 or param_index >= len(device.parameters):
                return ()
            param = device.parameters[param_index]
            return (device_index, param_index, param.str_for_value(param.value))

        def return_set_name(return_track, params: Tuple[Any] = ()) -> Tuple:
            return_track.name = str(params[0])
            return (return_track.name,)

        def browser_load(params: Tuple[Any] = ()) -> Tuple:
            #--------------------------------------------------------------------------------
            # ("track" | "return", index, expected track name, category, name, name, ...)
            # Walks the browser by display name from a category such as audio_effects or
            # plugins, then loads the item on the named track. The expected name guards
            # against a stale index. load_item is asynchronous for third-party plugins:
            # the reply lists the devices before the load, so read the chain afterwards,
            # and read it again before any retry or the device goes on twice.
            #--------------------------------------------------------------------------------
            kind, index, expected, category = str(params[0]), int(params[1]), str(params[2]), str(params[3])
            tracks = self.song.return_tracks if kind == "return" else self.song.tracks
            if index < 0 or index >= len(tracks):
                return ("error", "index out of range")
            track = tracks[index]
            if track.name != expected:
                return ("error", "index %d is %s" % (index, track.name))
            browser = Live.Application.get_application().browser
            item = getattr(browser, category, None)
            if item is None:
                return ("error", "no category %s" % category)
            for name in params[4:]:
                found = None
                for child in item.children:
                    if child.name == str(name):
                        found = child
                        break
                if found is None:
                    return ("error", "not found: %s" % name)
                item = found
            if not item.is_loadable:
                return ("error", "not loadable: %s" % item.name)
            before = [d.name for d in track.devices]
            self.song.view.selected_track = track
            browser.load_item(item)
            return ("ok", item.name, track.name, *before)

        self.osc_server.add_handler("/live/return/set/name",
                                    create_return_callback(return_set_name))
        self.osc_server.add_handler("/live/browser/load", browser_load)
        self.osc_server.add_handler("/live/return/get/num_returns", return_get_num_returns)
        self.osc_server.add_handler("/live/return/get/names", return_get_names)
        self.osc_server.add_handler("/live/return/get/num_devices",
                                    create_return_callback(return_get_num_devices))
        self.osc_server.add_handler("/live/return/get/devices/name",
                                    create_return_callback(return_get_device_names))
        self.osc_server.add_handler("/live/return/get/devices/class_name",
                                    create_return_callback(return_get_device_class_names))
        self.osc_server.add_handler("/live/return/get/mixer",
                                    create_return_callback(return_get_mixer))
        self.osc_server.add_handler("/live/return/get/device/parameters/name",
                                    create_return_callback(return_get_device_parameter_names))
        self.osc_server.add_handler("/live/return/get/device/parameters/value",
                                    create_return_callback(return_get_device_parameter_values))
        self.osc_server.add_handler("/live/return/get/device/parameter/value_string",
                                    create_return_callback(return_get_device_parameter_value_string))
        self.osc_server.add_handler("/live/return/get/device/parameters/min",
                                    create_return_callback(return_get_device_parameter_min))
        self.osc_server.add_handler("/live/return/get/device/parameters/max",
                                    create_return_callback(return_get_device_parameter_max))
        self.osc_server.add_handler("/live/return/set/device/parameter/value",
                                    create_return_callback(return_set_device_parameter_value))

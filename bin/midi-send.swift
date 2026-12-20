// Send raw MIDI bytes to one CoreMIDI destination, chosen by part of its name.
//   swiftc midi-send.swift -o <scratch>/midi-send
//   midi-send "MIDI OUT" BF 57 7F      (CC87 = 127 on channel 16)
// Refuses unless exactly one destination matches, so a wrong port is never written to.
// Bytes go out as given: running status, SysEx and channel are the caller's job.
import CoreMIDI
import Foundation

func name(_ o: MIDIObjectRef) -> String {
    var s: Unmanaged<CFString>?
    MIDIObjectGetStringProperty(o, kMIDIPropertyDisplayName, &s)
    return (s?.takeRetainedValue() as String?) ?? "?"
}
let args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2 else { print("usage: midi-send <destination name part> <hex bytes...>"); exit(2) }
let want = args[0]
let bytes = args.dropFirst().map { UInt8($0, radix: 16)! }
var cl = MIDIClientRef(), op = MIDIPortRef()
MIDIClientCreate("midi-send" as CFString, nil, nil, &cl)
MIDIOutputPortCreate(cl, "out" as CFString, &op)
var hits: [MIDIEndpointRef] = []
for i in 0..<MIDIGetNumberOfDestinations() {
    let e = MIDIGetDestination(i)
    if name(e).contains(want) { hits.append(e) }
}
if hits.count != 1 {
    print("expected one destination matching \"\(want)\", found \(hits.count):")
    for i in 0..<MIDIGetNumberOfDestinations() { print("  ", name(MIDIGetDestination(i))) }
    exit(1)
}
var pl = MIDIPacketList()
let p = MIDIPacketListInit(&pl)
_ = MIDIPacketListAdd(&pl, 1024, p, 0, bytes.count, bytes)
print("sent", bytes.map { String(format: "%02X", $0) }.joined(separator: " "), "to", name(hits[0]), MIDISend(op, hits[0], &pl))
Thread.sleep(forTimeInterval: 0.3)

"""How fast can an OPC UA client talk to this twin? Measures, on the machine it runs on:

  1. read round trip: one Read of the angle, request to answer
  2. write round trip: one Write of the torque setpoint (the client takes Remote first)
  3. control loop: read the angle and speed, compute a torque, write it; back-to-back, and paced at 1, 2, 5 and 10 ms
  4. subscription: how often data-change notifications arrive for the torque reading (it changes at every refresh)
  5. plant clock: plant seconds per wall second at 1x, from the server's PlantTime

Run with the twin already running:  python tests/opcua_timing.py [opc.tcp://localhost:4860/pendulum/] [seconds per test] [--coarse]
--coarse leaves the client on Windows' default 15.6 ms timer, to show the difference it makes.
The torque written is 0 throughout, so the pendulum is not disturbed. The client hands back to Local at the end.
"""
import asyncio
import statistics
import sys
import time

from asyncua import Client, ua

if sys.platform == "win32":
    # A client on Windows needs 1 ms timer resolution too, or every asyncio sleep lasts at least 15.6 ms
    import ctypes
    FINE = "--coarse" not in sys.argv
    if FINE:
        ctypes.windll.winmm.timeBeginPeriod(1)
    sys.argv = [a for a in sys.argv if a != "--coarse"]
else:
    FINE = True

EP = sys.argv[1] if len(sys.argv) > 1 else "opc.tcp://localhost:4860/pendulum/"
SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


def summary(name, ms):
    print(f"{name:<44} n={len(ms):>6}  median {statistics.median(ms):6.2f} ms  p99 {pct(ms, 99):6.2f} ms  max {max(ms):7.2f} ms")


async def child(node, *names):
    for nm in names:
        kids = {(await k.read_browse_name()).Name: k for k in await node.get_children()}
        node = kids[nm]
    return node


async def main():
    print(f"Client timer: {'fine (1 ms)' if FINE else 'Windows default (15.6 ms)'}")
    async with Client(EP, timeout=10) as c:
        unit = await child(c.nodes.objects, "P401")
        ang = await child(unit, "Measurements", "ZT401_Angle")
        spd = await child(unit, "Measurements", "ST401_Speed")
        sp = await child(unit, "Setpoints", "MC401_TorqueSP")
        hb = await child(unit, "Control", "ClientHeartbeat")
        ptime = await child(unit, "Simulation", "PlantTime")
        await (await child(unit, "Control", "ClientName")).write_value(ua.DataValue(ua.Variant("timing-test", ua.VariantType.String)))
        beat = 1
        await hb.write_value(ua.DataValue(ua.Variant(beat, ua.VariantType.UInt32)))
        await asyncio.sleep(0.5)
        zero = ua.DataValue(ua.Variant(0.0, ua.VariantType.Double))

        async def keep_alive():
            nonlocal beat
            while True:
                await asyncio.sleep(1.0)
                beat += 1
                await hb.write_value(ua.DataValue(ua.Variant(beat, ua.VariantType.UInt32)))
        ka = asyncio.create_task(keep_alive())

        # 1. read round trip
        ms, end = [], time.perf_counter() + SECS
        while time.perf_counter() < end:
            t0 = time.perf_counter(); await ang.read_value(); ms.append((time.perf_counter() - t0) * 1000)
        summary("1. read round trip", ms)

        # 2. write round trip
        ms, end = [], time.perf_counter() + SECS
        while time.perf_counter() < end:
            t0 = time.perf_counter(); await sp.write_value(zero); ms.append((time.perf_counter() - t0) * 1000)
        summary("2. write round trip", ms)

        # 3. control loop: read two values in one request, compute, write
        async def cycle():
            vals = await c.read_values([ang, spd])
            _ = -0.0 * vals[0] - 0.0 * vals[1]              # stands in for the controller's sums
            await sp.write_value(zero)
        ms, end = [], time.perf_counter() + SECS
        while time.perf_counter() < end:
            t0 = time.perf_counter(); await cycle(); ms.append((time.perf_counter() - t0) * 1000)
        summary("3. control cycle back to back", ms)
        for period in (0.001, 0.002, 0.005, 0.010):
            gaps, late, nxt, last = [], 0, time.perf_counter(), None
            end = nxt + SECS
            while nxt < end:
                nxt += period
                await cycle()
                now = time.perf_counter()
                if now > nxt:
                    late += 1
                    nxt = now                              # missed: start the next cycle at once
                else:
                    await asyncio.sleep(max(0.0, nxt - time.perf_counter()))
                t = time.perf_counter()
                if last is not None:
                    gaps.append((t - last) * 1000)
                last = t
            summary(f"   paced at {period * 1000:g} ms: actual period", gaps)
            print(f"{'':<44} cycles that overran their slot: {late / max(1, len(gaps) + 1):.0%}")

        # 4. subscription
        arrivals = []

        class H:
            def datachange_notification(self, node, val, data):
                arrivals.append(time.perf_counter())
        sub = await c.create_subscription(ua.CreateSubscriptionParameters(RequestedPublishingInterval=0, RequestedMaxKeepAliveCount=10,
                                                                          RequestedLifetimeCount=1000, MaxNotificationsPerPublish=0,
                                                                          PublishingEnabled=True, Priority=0), H())
        await sub.subscribe_data_change(await child(unit, "Measurements", "MC401_Torque"), sampling_interval=0)   # noisy: changes at every refresh
        await asyncio.sleep(SECS)
        await sub.delete()
        gaps = [(b - a) * 1000 for a, b in zip(arrivals, arrivals[1:])]
        if gaps:
            summary("4. subscription: time between notifications", gaps)
        else:
            print("4. subscription: no notifications")

        # 5. plant clock
        p0, w0 = await ptime.read_value(), time.perf_counter()
        await asyncio.sleep(SECS)
        p1, w1 = await ptime.read_value(), time.perf_counter()
        print(f"5. plant clock at 1x: {(p1 - p0) / (w1 - w0):.4f} plant seconds per wall second")

        ka.cancel()
        await (await child(unit, "Control", "ClientActive")).read_value()
    print("Done. The twin returns to Local within 15 s (the heartbeat has stopped).")


asyncio.run(main())

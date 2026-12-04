# Arrived, Departed, At Dock, actual event time (owner, 2026-12-04)

Sent as pasted text, verbatim:

> For the initial implementation, Arrived and Departed are sufficient at both pickup and delivery locations.
>
> For the At Dock view, use the period between arrival and departure at the shipper or receiver. We do not need separate check-in, waiting for dock, loading or unloading events at this stage.
>
> Keep Picked Up and Delivered distinct because they represent important changes in the Load's operational state and freight custody.
>
> Dispatch runs the show. The driver communicates with Dispatch, and Dispatch records the information. Driver apps, automated messaging and GPS integrations can come later.
>
> Dispatch should be able to record the actual event time rather than being restricted to the time the button was pressed.
>
> My principle is simple: once we have a solid foundation, adding more detailed checks and operational controls is much easier. Do not overcomplicate the initial design.
>
> Record this decision, preserve my original explanation, and continue the business workflow discussion. No code changes yet.

"""How long each task takes, in minutes, for somebody who does this for the first time next to a job.

Nobody has measured these. They come from counting: reading (110 words a minute, slow, because it's work and English is a
second language for many players), half a minute for each line of code, three for each step, one and a half for each
question. Then corrected by hand: more for downloads, for your own code, and for the mistakes that belong to it.
As soon as the game has seen a few of your tasks, your own speed counts (see plan.py)."""

MINUTES = {
    "0.1": 15, "0.2": 60,
    "1.1": 15, "1.2": 60, "1.P1": 55, "1.P2": 65, "1.P3": 70, "1.3": 70, "1.4": 15, "1.5": 90,
    "1.S1": 60, "1.S2": 60, "1.S3": 65, "1.G": 60, "1.6": 15, "1.7": 45, "1.8": 75, "1.B": 90,
    "2.1": 20, "2.2": 60, "2.3": 60, "2.4": 45, "2.5": 15, "2.6": 60, "2.P": 75, "2.C": 85, "2.D": 80, "2.7": 15, "2.B": 90,
    "3.1": 15, "3.2": 75, "3.3": 60, "3.E": 55, "3.T": 75, "3.P": 65, "3.F": 75, "3.4": 45, "3.G": 75, "3.5": 15, "3.B": 90,
    "4.1": 15, "4.2": 40, "4.3": 50, "4.4": 70, "4.D": 75, "4.F": 95, "4.S": 80, "4.R": 75, "4.A": 85, "4.N": 80, "4.5": 15, "4.B": 90,
    "5.1": 15, "5.2": 75, "5.3": 50, "5.N": 85, "5.4": 70, "5.H": 85, "5.5": 10, "5.B": 100,
    "6.1": 15, "6.2": 60, "6.3": 60, "6.4": 35, "6.5": 15, "6.L": 85, "6.B": 80,
    "7.1": 15, "7.2": 45, "7.3": 50, "7.4": 45, "7.5": 15, "7.B": 90,
    "8.1": 15, "8.2": 45, "8.F": 80, "8.3": 50, "8.4": 60, "8.L": 90, "8.5": 15, "8.B": 100,
    "9.1": 15, "9.2": 60, "9.3": 240, "9.4": 180, "9.5": 90, "9.B": 120,
    "10.1": 15, "10.2": 50, "10.3": 75, "10.4": 120, "10.5": 60, "10.6": 75, "10.B": 120,
    "11.1": 20, "11.2": 60, "11.3": 55, "11.4": 50, "11.T": 80, "11.5": 70, "11.6": 60, "11.B": 120,
    "12.1": 20, "12.2": 55, "12.3": 65, "12.4": 70, "12.5": 75, "12.6": 75, "12.B": 150,
}

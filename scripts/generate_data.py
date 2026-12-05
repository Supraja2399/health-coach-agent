"""Regenerate the synthetic datasets (deterministic).

All people, workouts, wearable summaries, and biomarkers are fictional.
No real data, no PII. Run: python scripts/generate_data.py
"""

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "synthetic"

MEMBERS = [
    {
        "id": "M-101",
        "name": "Alex Rivera",
        "goal": "build muscle",
        "level": "intermediate",
        "equipment": ["dumbbells", "resistance bands"],
        "limits": ["knee sensitivity: avoid deep squats and lunges"],
        "days_per_week": 3,
        "session_minutes": 30,
        "wearable": {"avg_sleep_hours": 6.5, "resting_heart_rate": 62, "avg_steps_per_day": 7500},
        "biomarkers": [{"name": "vitamin D", "value": "low", "note": "discuss with a clinician"}],
    },
    {
        "id": "M-102",
        "name": "Priya Nair",
        "goal": "weight loss",
        "level": "beginner",
        "equipment": ["bodyweight only"],
        "limits": ["lower back sensitivity: avoid loaded spinal flexion"],
        "days_per_week": 4,
        "session_minutes": 20,
        "wearable": {"avg_sleep_hours": 7.2, "resting_heart_rate": 68, "avg_steps_per_day": 5000},
        "biomarkers": [{"name": "iron", "value": "normal", "note": "within range"}],
    },
    {
        "id": "M-103",
        "name": "Jordan Lee",
        "goal": "run a 10K",
        "level": "intermediate",
        "equipment": ["none (running)"],
        "limits": [],
        "days_per_week": 4,
        "session_minutes": 45,
        "wearable": {"avg_sleep_hours": 7.8, "resting_heart_rate": 55, "avg_steps_per_day": 11000},
        "biomarkers": [{"name": "vitamin D", "value": "normal", "note": "within range"}],
    },
    {
        "id": "M-104",
        "name": "Sam Chen",
        "goal": "general fitness",
        "level": "beginner",
        "equipment": ["full gym"],
        "limits": ["shoulder sensitivity: avoid overhead pressing"],
        "days_per_week": 3,
        "session_minutes": 30,
        "wearable": {"avg_sleep_hours": 7.0, "resting_heart_rate": 64, "avg_steps_per_day": 6500},
        "biomarkers": [{"name": "cholesterol", "value": "normal", "note": "within range"}],
    },
    {
        "id": "M-105",
        "name": "Maria Gomez",
        "goal": "strength and mobility",
        "level": "advanced",
        "equipment": ["barbell", "rack"],
        "limits": [],
        "days_per_week": 5,
        "session_minutes": 60,
        "wearable": {"avg_sleep_hours": 7.5, "resting_heart_rate": 58, "avg_steps_per_day": 9000},
        "biomarkers": [{"name": "iron", "value": "normal", "note": "within range"}],
    },
    {
        "id": "M-106",
        "name": "Tom Baker",
        "goal": "improve sleep and energy",
        "level": "beginner",
        "equipment": ["bodyweight only"],
        "limits": [],
        "days_per_week": 3,
        "session_minutes": 20,
        "wearable": {"avg_sleep_hours": 6.0, "resting_heart_rate": 70, "avg_steps_per_day": 4000},
        "biomarkers": [{"name": "vitamin D", "value": "low", "note": "discuss with a clinician"}],
    },
]

# Each exercise: id, name, category, equipment, difficulty,
# contraindications (limit keywords it conflicts with), duration, description.
EXERCISES = [
    ("EX-01", "Goblet squat", "legs", "dumbbell", "beginner", ["knee"], 8, "Hold a dumbbell at the chest and squat to comfortable depth."),
    ("EX-02", "Romanian deadlift", "posterior chain", "dumbbell", "intermediate", ["lower back"], 8, "Hinge at the hips with dumbbells, keeping the back flat."),
    ("EX-03", "Push-up", "chest", "bodyweight", "beginner", ["shoulder"], 5, "Standard push-up from the floor or an elevated surface."),
    ("EX-04", "Dumbbell bench press", "chest", "dumbbell", "intermediate", ["shoulder"], 8, "Press dumbbells from a bench or the floor."),
    ("EX-05", "Band row", "back", "band", "beginner", [], 6, "Pull a resistance band to the torso while seated or standing."),
    ("EX-06", "Plank", "core", "bodyweight", "beginner", ["lower back"], 5, "Hold a straight-body plank position."),
    ("EX-07", "Glute bridge", "glutes", "bodyweight", "beginner", [], 6, "Lift the hips from a lying position, squeezing the glutes."),
    ("EX-08", "Walking lunge", "legs", "bodyweight", "intermediate", ["knee"], 8, "Step forward into a lunge and walk across the room."),
    ("EX-09", "Bird dog", "core", "bodyweight", "beginner", [], 5, "Extend opposite arm and leg from all fours, keeping the torso still."),
    ("EX-10", "Dead bug", "core", "bodyweight", "beginner", [], 5, "Lower opposite arm and leg from a lying position with a braced core."),
    ("EX-11", "Dumbbell shoulder press", "shoulders", "dumbbell", "intermediate", ["shoulder"], 8, "Press dumbbells overhead from shoulder height."),
    ("EX-12", "Lateral raise", "shoulders", "dumbbell", "beginner", ["shoulder"], 5, "Raise dumbbells out to the sides to shoulder height."),
    ("EX-13", "Barbell back squat", "legs", "barbell", "advanced", ["knee", "lower back"], 10, "Squat with a barbell across the upper back."),
    ("EX-14", "Barbell deadlift", "posterior chain", "barbell", "advanced", ["lower back"], 10, "Lift a barbell from the floor with a flat back."),
    ("EX-15", "Barbell bench press", "chest", "barbell", "advanced", ["shoulder"], 10, "Press a barbell from a bench."),
    ("EX-16", "Pull-up", "back", "bodyweight", "advanced", ["shoulder"], 6, "Pull the body up to a bar from a dead hang."),
    ("EX-17", "Lat pulldown", "back", "machine", "intermediate", ["shoulder"], 8, "Pull a bar down to the chest on a cable machine."),
    ("EX-18", "Leg press", "legs", "machine", "intermediate", ["knee"], 8, "Press a weighted platform with the legs."),
    ("EX-19", "Step-up", "legs", "dumbbell", "beginner", ["knee"], 6, "Step onto a low box or bench, alternating legs."),
    ("EX-20", "Band hip hinge", "posterior chain", "band", "beginner", ["lower back"], 6, "Hinge at the hips against band resistance."),
    ("EX-21", "Interval run", "cardio", "none", "intermediate", ["knee"], 20, "Alternate short faster running efforts with easy jogging."),
    ("EX-22", "Easy run", "cardio", "none", "beginner", [], 20, "Comfortable conversational-pace run."),
    ("EX-23", "Tempo run", "cardio", "none", "intermediate", [], 20, "Sustained comfortably-hard running pace."),
    ("EX-24", "Long slow run", "cardio", "none", "intermediate", [], 40, "Long run at an easy pace to build endurance."),
    ("EX-25", "Cycling", "cardio", "bike", "beginner", ["knee"], 20, "Steady cycling at a moderate effort."),
    ("EX-26", "Rowing", "cardio", "machine", "intermediate", ["lower back"], 15, "Rowing machine intervals or steady rowing."),
    ("EX-27", "Jump rope", "cardio", "rope", "intermediate", ["knee"], 10, "Skipping rope in short intervals."),
    ("EX-28", "Cat-cow stretch", "mobility", "bodyweight", "beginner", [], 5, "Alternate arching and rounding the spine on all fours."),
    ("EX-29", "Hip flexor stretch", "mobility", "bodyweight", "beginner", [], 5, "Kneeling stretch for the front of the hip."),
    ("EX-30", "Thoracic rotation", "mobility", "bodyweight", "beginner", [], 5, "Seated or side-lying upper-back rotation."),
    ("EX-31", "Hamstring stretch", "mobility", "bodyweight", "beginner", [], 5, "Gentle seated or standing hamstring stretch."),
    ("EX-32", "Shoulder mobility circuit", "mobility", "band", "beginner", ["shoulder"], 6, "Band pull-aparts and arm circles for shoulder range of motion."),
    ("EX-33", "Side plank", "core", "bodyweight", "intermediate", ["lower back"], 5, "Hold a side plank on one forearm."),
    ("EX-34", "Pallof press", "core", "band", "intermediate", [], 6, "Press a band straight out from the chest against rotation."),
    ("EX-35", "Farmer's carry", "full body", "dumbbell", "intermediate", ["lower back"], 6, "Walk while carrying a dumbbell in each hand."),
    ("EX-36", "Kettlebell swing", "posterior chain", "kettlebell", "intermediate", ["lower back"], 8, "Hip-hinge swing of a kettlebell to chest height."),
    ("EX-37", "Box squat", "legs", "barbell", "intermediate", ["knee"], 8, "Squat to a box with a barbell, pausing briefly."),
    ("EX-38", "Incline dumbbell press", "chest", "dumbbell", "intermediate", ["shoulder"], 8, "Press dumbbells on an incline bench."),
    ("EX-39", "Seated row", "back", "machine", "beginner", [], 6, "Seated cable row to the torso."),
    ("EX-40", "Calf raise", "legs", "bodyweight", "beginner", [], 5, "Rise onto the toes, slowly lowering back down."),
    ("EX-41", "Brisk walk", "cardio", "none", "beginner", [], 20, "Brisk walking at a pace that raises breathing slightly."),
    ("EX-42", "Swimming", "cardio", "pool", "intermediate", [], 30, "Easy laps at a comfortable pace."),
]


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    exercises = [
        {
            "id": eid,
            "name": name,
            "category": category,
            "equipment": equipment,
            "difficulty": difficulty,
            "contraindications": contra,
            "duration_minutes": duration,
            "description": desc,
        }
        for (eid, name, category, equipment, difficulty, contra, duration, desc) in EXERCISES
    ]
    (DATA / "members.json").write_text(json.dumps(MEMBERS, indent=2) + "\n")
    (DATA / "exercises.json").write_text(json.dumps(exercises, indent=2) + "\n")
    print(f"members: {len(MEMBERS)}, exercises: {len(exercises)}")


if __name__ == "__main__":
    main()

import RatingCard from "../RatingCard";
import BackgroundManager from "../BackgroundManager";
import LevelChart from "../LevelChart";
import ThemePicker from "../ThemePicker";

export default function ProfilePage({ rating, bgs, setBgs, bgSeconds, setBgSeconds,
                                      docs, onOpen, onDelete, theme, setTheme }) {
  return (
    <div className="profile">
      <RatingCard data={rating} />
      <LevelChart/>
      <BackgroundManager images={bgs} onChange={setBgs}
                         seconds={bgSeconds} setSeconds={setBgSeconds} />
      <ThemePicker theme={theme} setTheme={setTheme} />
    </div>
  );
}
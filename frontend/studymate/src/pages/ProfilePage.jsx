import RatingCard from "../RatingCard";
import BackgroundManager from "../BackgroundManager";
import History from "../History";

export default function ProfilePage({ rating, bgs, setBgs, bgSeconds, setBgSeconds,
                                      docs, onOpen, onDelete }) {
  return (
    <div className="profile">
      <RatingCard data={rating} />
      <BackgroundManager images={bgs} onChange={setBgs}
                         seconds={bgSeconds} setSeconds={setBgSeconds} />
      <History docs={docs} onOpen={onOpen} onDelete={onDelete} />
    </div>
  );
}
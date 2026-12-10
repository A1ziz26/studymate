export default function TagTopicFields({ topic, setTopic, tags, setTags, allTags, placeholder = "e.g. Lymphoedema" }) {
  const toggle = (t) => setTags(tags.includes(t) ? tags.filter((x) => x !== t) : [...tags, t]);
  return (
    <>
      <label>Topic</label>
      <input list="topic-list" value={topic} placeholder={placeholder}
             onChange={(e) => setTopic(e.target.value)} />
      <label>Tags</label>
      <div className="chips">
        {allTags.map(({ tag }) => (
          <button type="button" key={tag} className={tags.includes(tag) ? "chip on" : "chip"}
                  onClick={() => toggle(tag)}>#{tag}</button>
        ))}
      </div>
    </>
  );
}
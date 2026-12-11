# Transcript

Source: `final.mp4`  
Language: en (100%) | File length: 262.02s | Speech ends at 261.42s
Words: 658 | Segments: 49 | Pace: 151.0 words/min

> Read this against your script. Every missing word shows up here before your viewers see it.

**[0:00.00 - 0:05.32]** My name is Shivayogi and I have been into software development for more than 20 years.

**[0:06.16 - 0:11.86]** Today, let's understand one of the most important ideas behind fast-large language model inference,

**[0:12.28 - 0:17.06]** the KiVee cache. Imagine asking an eye assistant to continue a sentence.

**[0:18.08 - 0:24.38]** It generates one token at a time. A token may be a word, part of a word, or punctuation.

**[0:25.14 - 0:29.64]** To choose each next token, the model looks back at the tokens that came before it.

**[0:30.00 - 0:35.84]** Here is the problem. Without a cache, the model repeatedly processes the earlier context

**[0:35.84 - 0:42.72]** as it generates every new token. The longer the answer becomes, the more repeated work it can do.

**[0:43.34 - 0:47.10]** To see how the KiVee cache helps, let's look briefly at attention.

**[0:47.86 - 0:51.04]** At each transformer layer, the model turns token information

**[0:51.60 - 0:55.22]** into three representations, a query, a key, and a value.

**[0:55.82 - 1:00.78]** A simple way to think about them is, the query asks what information is needed,

**[1:01.24 - 1:05.62]** the keys help locate relevant information, and the values carry that information.

**[1:06.38 - 1:11.64]** When the model processes a token, it calculates key and value representations for that token

**[1:11.64 - 1:18.12]** in each attention layer. Because earlier tokens do not change during ordinary left-to-right generation,

**[1:18.70 - 1:23.10]** their keys and values can be saved. That saved collection is the key value cache,

**[1:23.10 - 1:30.20]** or KiVee cache. Now, when the model creates the next token, it calculates the new token's information

**[1:30.20 - 1:33.96]** and reuses the cached keys and values from the previous tokens.

**[1:34.82 - 1:38.42]** It does not need to rebuild those same representations from scratch.

**[1:39.30 - 1:42.24]** Think of reading a long document while taking notes.

**[1:43.22 - 1:47.54]** If you need to answer a question after every paragraph, you could re-read the whole document

**[1:47.54 - 1:51.12]** each time, or you could keep useful notes and refer to them.

**[1:51.84 - 1:55.30]** The KiVee cache is like those notes for the attention mechanism.

**[1:56.10 - 2:01.40]** It is not a copy of the original words. It is model-generated information that helps the next

**[2:01.40 - 2:07.44]** step use the context. The process looks like this. First, the prompt is processed,

**[2:07.84 - 2:12.54]** and its key value entries are created. Then the model generates a token.

**[2:13.28 - 2:16.04]** Its new key value entries are added to the cache.

**[2:16.64 - 2:20.54]** The next token uses both the earlier cache and the latest entry.

**[2:21.20 - 2:26.32]** This continues until the answer is complete. The result is faster token,

**[2:27.12 - 2:31.08]** buy token generation because the model avoids repeating some work.

**[2:31.70 - 2:35.50]** That can improve response speed and help serve more requests efficiently.

**[2:36.18 - 2:39.04]** But there is a trade-off. The cache uses memory.

**[2:39.84 - 2:42.98]** As the conversation gets longer, the cache usually grows.

**[2:43.78 - 2:47.38]** Bigger batches and larger models also need more cache memory.

**[2:48.06 - 2:53.98]** So KiVee cache can reduce repeated computation while increasing the amount of memory needed

**[2:53.98 - 2:59.42]** during generation. This is why inference systems use different cache strategies.

**[3:00.22 - 3:07.06]** A dynamic cache grows as tokens arrive. A static cache reserves a set amount of space in advance.

**[3:07.88 - 3:12.84]** Sliding window approaches keep only a recent section for models designed to work that way.

**[3:12.98 - 3:19.84]** Some systems also compress or offload cache data to balance memory, speed, and quality.

**[3:20.46 - 3:25.98]** These approaches have different trade-offs. So there is no single best setting for every model or

**[3:25.98 - 3:32.88]** workload. Another way to reduce cache size is to change how attention heads share keys and values.

**[3:33.68 - 3:39.64]** For example, grouped query attention lets groups of query heads share fewer key value heads.

**[3:40.24 - 3:45.46]** This can lower memory use while the model's quality depends on how it was designed and trained.

**[3:46.20 - 3:52.58]** So remember the main idea. The KiVee cache stores keys and values from previous tokens

**[3:52.58 - 3:56.94]** so an autoregressive model can reuse them while generating the next token.

**[3:57.62 - 4:02.60]** It helps reduce repeated computation, but it consumes memory that grows with context.

**[4:03.32 - 4:06.62]** The next time you see a language model generate a long answer.

**[4:06.62 - 4:13.00]** Remember that behind each new token is a growing set of cached context helping the model keep going.

**[4:13.76 - 4:17.88]** I'm Shivayogi. If this made KiVee cache easier to understand,

**[4:18.34 - 4:21.42]** follow for more practical AI and software engineering explainers.

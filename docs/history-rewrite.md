# Reescrita do histórico

Este repositório é uma cópia do original, com o histórico reescrito antes de publicar
([ADR-0017](adr/0017-public-repository.md), [publication.md](publication.md)). Os hashes citados em
documentos e relatórios escritos antes do corte (até a Sprint 10, task 10.8) são os do original; a
tabela abaixo leva de um ao outro (basta procurar o prefixo). Os registros posteriores ao corte citam
os hashes deste repositório. Hashes citados em mensagens de commit a ferramenta já atualiza sozinha.

## O que mudou

- Autor, committer e tagger de todos os commits: `Lufe Digital Wave`, com o endereço noreply da conta
  no GitHub (decisão do autor do projeto em 02/12/2026, que fecha a pergunta aberta em `publication.md`).
- A pasta `proxima-conversa/`, com anotações de trabalho que traziam um caminho local, saiu de todos os
  commits.
- Nada mais: nenhum commit foi removido ou reordenado, e o conteúdo dos outros arquivos é o mesmo.
- O primeiro commit depois da reescrita acrescentou este arquivo e uma linha no `.gitignore`.

Ferramenta: `git-filter-repo` 2.47.0, uma execução, com `--mailmap`, `--invert-paths`,
`--prune-empty never`, `--prune-degenerate never` e `--replace-refs delete-no-add`.

O primeiro nome do autor continua no texto dos documentos, nos registros de quem aprovou o quê.

## Tabela (114 commits, do mais antigo ao mais novo)

| No original | Nesta cópia | Mensagem |
|---|---|---|
| `28ea77f86fc55839019f861013f03409c6bfddc4` | `cd0f556c742ea55eb45fabcdbcfc7fbcc5d91ae1` | chore: initialize repository with ignore rules |
| `f69d4c9418202de8b2122a65a5f553ae8bc3b915` | `ae93812eb70fe38e995dd7bb4b4d5241f9452063` | chore: add python tooling and local quality gate |
| `325a085b5486681a0c17aebc37812bdb69cc09a1` | `eb6478e94322de863b17c58c5218053d238a4cc4` | feat(data): download the dataset and verify its checksum |
| `cd24beca2504f593cf3988824bd7b4eff40425d4` | `579b023dd8addfaac21d253de8679e02fad5c827` | feat(data): build leakage-safe tables with a temporal split |
| `73d61042acc25187a8fec3af5db85d038a7fe7fa` | `1d399352b111e84e4d5c3868e1b5c18f36ef73ef` | feat(infra): add local postgres, redis and mlflow stack |
| `adb0602df2ac8c38e44929de4b8f26651679cbd4` | `768d814e442a87dd1372060b6ad095e54c60e2f7` | docs: add project constitution, spec, architecture and decisions |
| `e442afadbbf644aae5413affb96c387f3f9a23cb` | `32f628756176c00fef83505d0569b83ba9c7e3e2` | docs: record phase 1 evidence and handover |
| `3efc4729f326c56ec35af89afd8590cbc25e249d` | `27d7c177f924e78eeb98c0b0ae66c032b3d562d1` | docs: state only the measured download size |
| `05eb168f8f648bd70b4edfa413c19b3621e25449` | `2b8887b562fb563506b6706c58a8cc1622161ef5` | docs: back open claims with evidence and add phase folders |
| `573ffb91c5c5edaad1d29ecbeacfe1ce064b0295` | `ec6c2b9c5d32f14404a02537eb1c992a93a9b169` | merge: phase 1 foundation and data |
| `ac54574b47ba44613c6a8de239d3d61c1e403509` | `6962539537e884e716872b03594cf42882709c6d` | docs: record approval of the temporal split |
| `042945794ce3dc1e3f76e5abe697860345cd5d74` | `9f82955ae93e4e245d9cbea37fddfc3b002b2261` | chore: add feast and the integration test marker |
| `fefe0fc736737d373c454ca661230b2bbd9a1f7a` | `3b54921f53686fd407e57049b3f7352de899a75b` | feat(features): detect leakage by invariance to unknowable data |
| `f3b063e0a2f5101533ee1e2b52d6e6d24cd6ee46` | `b800bc0df7eeb4c915549f089a867e5c4eda38a0` | feat(features): build point-in-time features with deliberate leak traps |
| `17960f18bb9b9dfe1755794611331291261726d5` | `b6999f3ab75d2fc58d77e39dc4417431c643e4fa` | feat(features): register feature views and compare online with offline |
| `c233775ab579d9e4c8fccce47f4b484486ac9f89` | `b62cb03cca2b135b95db88436df1961c6412c27c` | fix(features): keep the join bounded and the online store fresh |
| `a5643cdc47819f5aad19e4f2a1502c22ae8eb205` | `8eebf4264b0754e5735603c7980c0f158afe58d1` | feat(features): add pipeline, training join and real data audit |
| `78057992690b0291ebc808ed8a48048302b4418f` | `fe487370493447ddb9708b8d0664b7853d240b19` | ci: run feature coverage and Redis integration tests |
| `cc0ea18e4c82007f2ac384d35c2e330280a79988` | `d6f2ebd9be9f07cdd03917e8db3899ac64d37b93` | docs: record the feature design and phase 2 evidence |
| `0e6ce3ad6e42921a1bd241479556ed0a3eb8b090` | `8aca89c68dd7aec231fbd1a6abf637cef0287829` | docs: update the current state for phase 2 |
| `6fa98110e6ef49a034275efecf8b7487c940d2b5` | `aa6b2e496915fac5cb1d05befcec818423d8c4fa` | fix(features): audit served tables, never expire application facts |
| `479d0fb7a369ea50b1b7957d99da3a48956bad49` | `fb21df75bbb1b5587b815aa54e0f59f98af1faa9` | docs: align the phase 2 evidence with the final measurements |
| `afdbff0936ea421d33e9343e67d8b731685bbca4` | `17e4e6249bfa1399cc6543cee0697727288f12e4` | docs: run the remaining phases in sequence |
| `ea40137408c65b6e1714dc4f15860d86a9a79f34` | `8c8f629d481de76d7d570071e93e5fb1c409ba7d` | merge: phase 2 leakage-safe feature store |
| `b70f732e7b7094e2621f9540a6b12b4e657896ed` | `bdc5c1b03a1cbc62618e1c572f155d542b262d5f` | docs: preregister the evaluation protocol before training |
| `7fb4090c5b709fac295ff9bf6d5e5eb253c4bb58` | `c03f1e55885866b93e5da716a421973f4e477f42` | chore: add training dependencies |
| `58ba48c92d10635794ab3ac5455ffdea8ef03b9e` | `4569ed16bfa10e08bb7d3d275154395bcec77ddd` | feat(training): add metrics, time slices and a frozen golden sample |
| `cb6dc6752934d8ce6b1764a048887a0fad97a3a6` | `4935e4435a6de7faa1bd0610b24e2ee45cb825d0` | feat(training): add feature groups, two candidates and decision rules |
| `6a838483a3e4dd3548de4333dd2a6aff6295e5c2` | `b7bf46e1ca3d62bb028c3fb3583f6ea07177e302` | feat(training): train, calibrate and register candidates in MLflow |
| `4d9ea22e44f4fe9d93cba03bc42b18025378533b` | `df2b83aa4ea242742c66013898bed8737f0dbbcb` | fix(training): keep MLflow run links off the Windows console |
| `1fee0c11d91611cc3579eea63bc52b6acd6668f0` | `e2ab559b663d2af3df8ca74a80b345433d564b61` | feat(training): add the hindsight backtest and the first training report |
| `5bb6998ee695a659f1ea2ee32a3c90f2e0f273d4` | `8181dc14a037ac9eaed6509de9e5e68acdbfaf63` | chore: record phase 3 progress and ignore reports in the dirty flag |
| `dc4c4d841fa39f284bac56c08453c6e87bdc7161` | `d20770cba2e40712f064740642a6bcbed08d2eae` | docs: record the hindsight backtest of the first models |
| `1f7d3c6c016835e30c5ef50d2cf29e9011ab12e6` | `1f4ef1db375d44cc3993f98851fff4913256fa9e` | test(training): cover the alias rules locally and against the server |
| `8834f9e62100d7c4b8900366009a29a2daeb6804` | `55095a14fefa1ef275e884ed029af3a5064ae701` | docs: add the model card and close phase 3 |
| `709b6668870c2ef0c0a9000fb6e335b7aa545e68` | `629fe358d0c09729613cfcc527729c60fc84bbb7` | merge: phase 3 training and model registry |
| `f246621c686312cc6e47ea1eda3f461dd4917825` | `dc31722ffaf3af3f6624ed5997a24558ea16ab59` | feat(decision): add the profit rule and preregister how the cutoff is chosen |
| `d7efd286c781fe4f9553f7aed961936aea1c255d` | `5b9239b54978a98422f38172c667042831f47cbd` | feat(decision): derive the economics, choose and record cutoffs per model version |
| `c6bc0c8001ba3cd2fb3475a8f352da64e02d20c7` | `6bda035a578b775f1d30f01a7e929cb096a3b658` | docs: record the profit decision and its failed backtest |
| `955b8427ef502f3fd977906172b16e1b6e3e3cd6` | `70b1df0bddc3651e2ea80eeced17c5cca676ed32` | feat(decision): read recorded cutoffs in one place and refuse silent rewrites |
| `ce95698e966f054474df7137881048454cfe494b` | `76ef5555074ac45f8b66d876b1e6107433f42ccb` | merge: phase 4 profit-based decision |
| `422e4c654cd171bfa607eea47d55f959248064d3` | `b5da4210530c67dac2763700b773f36905db1ebe` | chore: add serving dependencies |
| `8352fbce05ab9c4495aaac24d138c6111b022dda` | `4d7cf937e7d0a5b9d0b4c7ea15e3adec26b18f15` | feat(features): tell unknown loans apart and record the loaded month |
| `79edc9ade594b745a1c231c0b0f73c8314e76059` | `7ef393148a13ce40c8b81b44f54d2a0c93d9851b` | feat(serving): add the scoring API with one shared decision path |
| `cbe3c656c7fdd7c87b123008e75f070037574650` | `4fab1a9d2f61cd3a631da2653087300394f00d00` | feat(serving): add batch scoring, parity check and load test |
| `a4f8987af915a882076fb98cc31a9e4e2103faea` | `9e5cb3e31ddf1f5006557cad24794003672bff14` | feat(infra): run the API, Prometheus and Grafana in the local stack |
| `112a6682ac0fe7d0d891078867048645d14a8841` | `62cb99818a0b2861f15a2de87798a61322088cd7` | perf(features): reuse the Redis connection when reading the loaded month |
| `c50d2807577b974e890312af42e17b2c66fef758` | `63f5b5f9728e94b3b090a5d8bb7031c23dfe29f5` | fix(serving): let one request set up the feature store after a cold start |
| `050661cb7896419c79ace26680b6cdec8d506b52` | `028690d18cdd88ea54a26c02acea0944ef2d1320` | test(serving): compare online and batch scores and report answer statuses |
| `1a754e7d2373f1d3b8ea02e5469d1208979e9d90` | `9aebebec9f4f14063ef2b1c4aa14e66c86b8b607` | docs: record the serving decisions |
| `ed5bbe5edf67b42f60718b2ad2d99489a4f9a1bb` | `2aaac965e05d8a0f0b7470e5dfa1fbb8bbb913d0` | docs: close phase 5 with parity, latency and dashboard evidence |
| `defb4a04f09e1daa903a7dcbd7a67a53af8399bc` | `d6866494c7fd8438f0a37cbf3fb65e96f5e64607` | docs: refresh the feature parity report |
| `c221a3079449934a6ee041049c4b3831500756e7` | `57d8ababc512f49b9db5cbf8fec4035f1031378d` | merge: phase 5 online and batch serving |
| `f5945728390a51b170dd932d13c535635a2f4faf` | `5b77efaa36f2d22c28280c732f65dc97b7cb00f1` | fix(privacy): switch off library telemetry before the libraries load |
| `d3952b20943468f7fc0412a690af5963b1f082f1` | `8f736da478b0eecefdc5a3cf3db7e34f17d37bf6` | chore: add evidently outside the API image |
| `e9b2fbeee3119d5865aa0d400ce41fa1514a2af4` | `52f3a8c4e2e9682b4008d27fc4967a4cea2ddff0` | docs: fix the drift rule before measuring any window |
| `13f1a92b505941e22048148baa7cacb8c6e5ab83` | `3b2d7763d1370c9ec5576d042070bb384beb35e7` | feat(monitoring): detect PSI drift with Evidently and injectable demonstration drift |
| `e2565ceb95aec7ce2542dd87176357b8f5ff7e52` | `325015d0b8b06a9df062c3ce7f58b621b384ce09` | docs: close phase 6 with the control, injected and production drift evidence |
| `6767885adbb2400e496751a32bfabd714aac872d` | `0bb6cc2ed685ce6af1e38551866e1df2d6fa535f` | fix(monitoring): keep evidence per version and align the report verdict |
| `eeab57da38a84af61a0c31e4be6d8a945b75c838` | `6ac8e85012ff3528f024c8473c739528b1344c9f` | merge: phase 6 drift monitoring |
| `fa0cd21881921f347dbb0777da2bf422d458afdd` | `565b23d809d975df22a9c4c046c04638cd2392d0` | docs: fix the promotion gate before the first retraining |
| `ffc14e64bec2a812a31e034943c9b283d74a8912` | `22e2ede67cd71bafb483ca0551046110c2c12ca9` | chore: add prefect and its local server |
| `b7ac6f390ee8fd3c79d04981987065cb3c351bf7` | `5dce1f2cc2e5e6b4dd3cd36582735052456a23b4` | feat(training): hold the latest cohorts out for the promotion gate |
| `7e56e99f8028199b965c36548ce3632b5ced9b5e` | `e2c7608f61dcd1aa29d6fb5bbf20859623fa7855` | feat(pipelines): retraining flow with a promotion gate and rollback |
| `c12b2d615f6bc230d0d246e95e1e8b152d8c4980` | `7429a7b9db64d65382e8618a05d715967a851442` | feat(pipelines): compare both versions afterwards and promote by hand |
| `de6602aad1c33038d5b5c5b582d62b163af1b1d7` | `e0b91f4bdd7299cb9f00cfd565f5ad5ea6d2bb56` | docs: record the two retraining scenarios, rollback and what happened next |
| `034d3ba89c01f5de5124089dfe89db40540ec96c` | `99b212b94e5366afe81d03e97f1bf7b5edd86597` | docs: drop the local path from the handover prompt |
| `0421c34a7a90150d11c23b34bd32fd4dae84ff26` | `3dbd03e86fefce037dc1a00381e842d8c7ec9fc4` | fix: protect recorded evidence, drop the unused simulated path and run services in CI |
| `e30e4761fbf116d5269c81cf217490a08ed4c65e` | `0af23af152c4da478df76f48db775f08d91d90ce` | merge: phase 7 retraining with a promotion gate |
| `cde593c1c008a6c08101bdca41ebfb64d8753af1` | `dd637715d5db1996645264bbb2985f9d39020c80` | fix: address the eight findings of the pre-release code review |
| `58b05f49b100e0c4dc3e19136e534fdb6e9b10d0` | `c42df1ed92f6d0a2409ff00de400846a16459d98` | fix: stop trusting the model artifact and close browser paths to the local services |
| `2b3b15ee8bd26ee55f32658973eb7292af348a91` | `c5e62df48e763580a1d5aeb578f3680f8a52f7fd` | docs: rewrite the README as a case study and close phase 8 |
| `179a32a8b68baa0146683a2ceca73bcfca074f0a` | `5c1808f757f79b63d74c42274169e384ba08175a` | docs: close the gaps found in the last review of phase 8 |
| `bf3da937dee5cee76cc37c5b6348addb0677d16b` | `4717db0e2a6d36302225749c6e7a4575ebb07919` | merge: phase 8 release 1.0 with case study, security fixes and review fixes |
| `3557a495baec3241a99a9aa4663249d1fa92cdc8` | `e5e3e8ba8db2de7a642ad72cde02c6bfbafeef30` | feat(explain): explain decisions from model contributions with a checked local LLM |
| `2eaa8bcc16eaff1256f7872a921d8490d2fa9cba` | `15299b302f26d8fc268b7403c1be14959807f64f` | fix(explain): allow only known words around a reason |
| `bb2264b920636de91ac0da174d96486287abd4a8` | `4d4580c65e1e2a73ebc2054d74f519ecc0df2bc6` | fix(explain): close the findings of the phase 9 reviews and record the reserved run |
| `46dfe381fc4040dbc321b5dfed3fc81cd45a9285` | `8d0434884d04609103fb93d106f10a894ebebc35` | docs: record phase 9 and make the model the default as ADR-0016 requires |
| `728028975dc09165703c9cc7c6f29935681b9d83` | `258c53e9352dd269e4df098c9530c6c0e1219978` | docs: record the clean clone check of phase 9 |
| `9cf4b206df0c7dc0a2000137e2549ce018365d1a` | `6dfe07786b304390e0e6dcb8f694107aec0f21a4` | fix(explain): protect the recorded reports and end cleanly on other weights |
| `16316152f18efceff41bec4b3146470117f6f724` | `1d8d7ca0d0b3d162600bd56c48df64352b034321` | merge: phase 9 explanations with a checked local language model |
| `38587eef49652effd21b9af7eb4d4657b25c5258` | `9d7dd84db5dc2a1917705fb79740c3fbd3c1229b` | feat(explain): make the fixed text the default again |
| `cb26a05402378a401f09a85042e5cb4453d565a5` | `179f6f902cb91c529cf879f5cd7180cbdfb60d63` | fix(deps): take semver 3.1.3 for CVE-2026-140095 |
| `c8156ce00a1b91636bf790b2932e8558348662e9` | `779eaabb79f15039ebfe65001aaf76af4460a136` | merge: fixed text as the default explanation and the semver fix |
| `8d39f3723bca6bfd3772d11edbbd3e4ef451b852` | `76500640bf9a95cf702449f943df07680250a3af` | docs: plan sprint 10, publishing the repository |
| `bd1c12b55f972fef0eade9038df2172ff58a7f68` | `60da086f93a1d35f3c46eed33ff2c3472d4046f8` | docs: widen the publication checks to the whole history |
| `f0a0abb971b0c54266bb8eb4675782198ce3d214` | `eedb107d92b58cae8f1d502b3ef3baf6911b13ff` | docs(adr): accept the feature allowlist with what was measured since |
| `439d0af28e713337e571c3236e045cc8da58c280` | `87d2ed6d13de214a8352a5630e581160a51a35a8` | docs(adr): accept the MLflow aliases and drop the stage tag it never had |
| `3b290240146ac9913365154b6ff6176701d01654` | `b53c981716398058e5078116c8fbe10f9f8323ea` | docs(adr): accept the runtime and supply chain rules |
| `137db57d2165fc3dd29bb819edbf8e873973efd1` | `8ccf4e5b5603828a0b3f28bbe305a3afdcc6074d` | docs(adr): accept the feature design and mark the exploratory timings |
| `9984b510579ac714de2a9d702bc538ec82587fd9` | `6592134d278408de1340e2aa0e787d2153a90e5c` | docs(adr): accept the evaluation protocol and record its order in git |
| `e001c34bc2930708982abd0472dcc1e91b84eb03` | `c709e6c9c605b3ba03af4d1fb91c69ffb912d054` | docs(adr): accept the profit decision and state its failed backtest |
| `31bbc534234d1d79eb1f71be67b9ad4c0e513493` | `54d35dc947bcecb52a99213602662b9adfd0d729` | docs(adr): accept the serving design with what was measured since |
| `86bfeec57615a38a9d51be481e40e3ea595f5f94` | `63bf04b850166f245f02856335f03146854cf841` | docs(adr): accept the drift rule and state how often it fires |
| `f17ffc1141d2280697341b129e52e62324f97c44` | `931c00e73d1910bcf08e3621329390b041e70660` | docs(adr): accept the promotion gate with both outcomes and the hindsight check |
| `8352bb244dab4cd5d79f92c8b9d748c2ecb2fa7b` | `e777715cc0ab71679ad0a5e34c05fc34e1c916cc` | docs(adr): accept the trust boundaries |
| `50712827053887e34a03baae7dd91db24e08a5bb` | `7a8635e0ae72c035c10122787f3bac04526dce0b` | docs(adr): accept the explanation rule and close the ADR review |
| `085c91c29aeff5d272df1c34b700805052a88c42` | `84ea639ffffff9ba68a04961b35dbf5bd4080ed9` | docs: close the ADR review and refresh the sprint status |
| `7228017a364eb73f08b86149e87ef04cbff44433` | `2cb7ecdbd7c1fd5f62b80309cdbc105d6e0bf250` | docs: accept ADR-0017 and allow the public repository in the constitution |
| `a79c4001c4e9cb4beb5b93940e8d0e0e8d280c20` | `640bcba9d8ef3fc9a797273e7f46b45916ca34c7` | feat(scripts): scan the whole history before publishing |
| `892a65094f394415bafee1eacf657211b6846472` | `6d7b8dd778e34065b8f26696ad65499079fc4ced` | docs: add the MIT license and a post-mortem of a real finding |
| `206375bf9e9ee6bfab386b3784e4c283f0f81c69` | `a67e012c7dba9daf690cc9657929aca5e66f39fc` | docs: tighten the post-mortem sources and record what the scan still lacks |
| `797a9575046a52ae3f8f57b76437f91fd3976988` | `f7a54e1b46d61c37cedbf137b35703a07ba067ae` | docs(readme): open with what was measured, including what failed |
| `9ed07297c2d7c82b0e4bde49bc0bdf21f65b45f6` | `feba9b4c5e5d3a330fab4624ced70b066576e795` | feat(scripts): let the scan fail only on what nobody has read |
| `208d2deeb168a01287339b774804719da1bcd0b3` | `1f9e91a85d1d403d2071cdf90e04a5633c31ba62` | docs: record the approval of the post-mortem and the README opening |
| `9862d6192158e419177271f7a7f9284b5a88ff00` | `3dd5ccb22283a149ea624fe3488128e0815f6a53` | docs: record the green gate of the publication branch |
| `e1080acce7d7c1ae30620d973c218804a37dfc5b` | `1a0fffae6c9233b94e1eb5abab0dd5c3cb39d5ed` | docs(readme): show the pipeline in screenshots of the local stack |
| `45cfb55080429f72b4b52a0056f75d937f5c068b` | `a7dcc9c117996a89b4d8fd8ce1374612fffb0d0b` | docs: record that the load test behind the dashboard image ran slower |
| `dc2c4924b0755ac86d451f0fdbec8a8497ad1c4a` | `31587cec2fc4cfba968adb8645f2dbc9b5026a6c` | feat(monitoring): show the dashboard and the README charts in Portuguese |
| `05717b16849cffc7156e1871081946e3f3fede8c` | `8ca3191ec34a787745392a7c28e2e4344c5fb3a7` | docs: record the green gate after the Portuguese dashboard |
| `bfb88efdac894c6bd487dace75c4006545d0aed4` | `ee3729af126b5cdf2cb588a973da4e41789742b5` | docs: close the original line as version 1.2.0 |
| `5967d726a9a8bdf2f2ef53d929139e7ddeef6808` | `d8834de6dfd65fc93c9804032b43de66cf4b0a03` | fix(scripts): close the gaps the review found in the publication scan |
| `241d330d28a5279834afdfe2fc73722063e02cd0` | `9c059a07bbec9141a23c7765be3a1af10d79a96d` | docs: record the green gate that closes version 1.2.0 |
| `9b1d759bd7812da292ae44d99abeb8e7277f400e` | `3e5325063c4ed11eb6ab22077f8fa348fc4748aa` | merge: sprint 10 preparation for publication as version 1.2.0 |

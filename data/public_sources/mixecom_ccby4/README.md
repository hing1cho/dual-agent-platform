---
license: cc-by-4.0
task_categories:
  - text-generation
  - visual-question-answering
language:
  - zh
tags:
  - e-commerce
  - agent
  - tool-use
  - customer-service
  - multi-modal
pretty_name: Mix-ECom
size_categories:
  - 1K<n<10K
---

# Mix-ECom Dataset

Data files for **Mix-ECom**, a benchmark for evaluating LLM-based agents on e-commerce customer service tasks. See the [code repository](https://github.com/zhourax/Mix-ECom) and [paper](https://arxiv.org/abs/2509.23836) for the agent, evaluation harness, and usage instructions.

## Contents

```
.
├── eval/
│   ├── eval_gt_a.json     # After-sales split (91 samples, text + image)
│   ├── eval_gt_d.json     # During-sales split (100 samples, text + video)
│   └── eval_gt_l.json     # Logistics split (108 samples, text)
├── database/               # Simulated e-commerce database (shop / order / item / logistics / user / product)
├── images/                 # Product & complaint images referenced by the after-sales split
└── videos/                 # Live-stream clips referenced by the during-sales split
```

All identifiers (user IDs, order IDs, addresses, phone numbers, etc.) in this dataset are synthetically generated and do not correspond to real individuals or transactions.

## Usage

Download and place under `data/` in the [Mix-ECom code repository](https://github.com/zhourax/Mix-ECom):

```bash
hf download zhourax977/Mix-ECom --repo-type dataset --local-dir data
```

## License

CC BY 4.0 — see [DATA_LICENSE](https://github.com/zhourax/Mix-ECom/blob/main/DATA_LICENSE) in the code repository.

## Citation

```bibtex
@misc{zhou2025mixecommixedtypeecommercedialogues,
      title={Mix-Ecom: Towards Mixed-Type E-Commerce Dialogues with Complex Domain Rules}, 
      author={Chenyu Zhou and Xiaoming Shi and Hui Qiu and Xiawu Zheng and Haitao Leng and Yankai Jiang and Shaoguo Liu and Tingting Gao and Rongrong Ji},
      year={2025},
      eprint={2509.23836},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2509.23836}, 
}
```

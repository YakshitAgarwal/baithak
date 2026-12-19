# One image for every Python Lambda. Pick the function with the image CMD override:
#   handlers.solve.handler            handlers.verify.handler
#   handlers.simulate.handler         handlers.simulate.aggregate
#   handlers.suggest_fixes.handler    handlers.parse_rules.handler   handlers.persist.handler
FROM public.ecr.aws/lambda/python:3.12

COPY requirements.txt ${LAMBDA_TASK_ROOT}/requirements.txt
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY domain.py model.py rules.py verify.py replan.py relax.py edit.py simulate.py gen_data.py layouts.py ${LAMBDA_TASK_ROOT}/
COPY handlers/ ${LAMBDA_TASK_ROOT}/handlers/

CMD ["handlers.solve.handler"]

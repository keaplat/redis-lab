# Ambiente opcional com Redis Sentinel

O protótipo Python da raiz roda sem VM. Esta parte usa uma VM Linux independente para demonstrar a parada de um único processo. A aplicação de exemplo e o cliente de monitoramento rodam no Windows.

## Preparação

Use Windows x64, Python 3.14, OpenSSL 3, QEMU para Windows e a imagem Virtual x86_64 do Alpine Linux. As versões usadas no experimento foram QEMU 11.2.0 e Alpine 3.25.1. Use uma pasta privada para os dados, separada do repositório. Os caminhos padrão podem ser alterados com as variáveis de ambiente `REDIS_LAB_VM` e `REDIS_LAB_DATA`.

1. Na pasta `%LOCALAPPDATA%\redis-lab\vm`, coloque a distribuição do QEMU em `qemu`. Os executáveis devem ficar em `qemu\qemu-system-x86_64.exe` e `qemu\qemu-img.exe`, com bibliotecas e firmware em seus locais originais.
2. Salve a ISO oficial como `alpine.iso` na mesma pasta da VM. Confira o SHA-256 disponibilizado pelo Alpine. Extraia da ISO os arquivos `boot/vmlinuz-virt` e `boot/initramfs-virt` com a estrutura indicada abaixo.
3. Na raiz do projeto, prepare o ambiente uma vez pelo PowerShell.

```powershell
$vm = Join-Path $env:LOCALAPPDATA 'redis-lab\vm'
tar.exe -xf "$vm\alpine.iso" -C $vm boot/vmlinuz-virt boot/initramfs-virt
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m infra.imagem
.\.venv\Scripts\python.exe -m infra.preparar
```

O primeiro módulo extrai os binários e as bibliotecas necessários da imagem oficial fixada por digest. O segundo cria certificados locais, credenciais aleatórias, as configurações e um disco virtual de 2 GiB. Esses materiais ficam em `%LOCALAPPDATA%\redis-lab\dados`. Não distribua essa pasta. Os certificados de cliente e servidor são válidos por 180 dias.

## Execução

No primeiro terminal, mantenha o controlador da VM em execução.

```powershell
.\.venv\Scripts\python.exe -m infra.maquina
```

Quando aparecer “VM pronta”, no segundo terminal consulte o estado. Aguarde os três Sentinels indicarem o mesmo principal e as duas réplicas exibirem o vínculo ativo.

```powershell
.\.venv\Scripts\python.exe -m alta_disponibilidade estado
.\.venv\Scripts\python.exe -m alta_disponibilidade cache
.\.venv\Scripts\python.exe -m alta_disponibilidade permissoes
```

O comando de cache remove somente a chave de demonstração do catálogo para comparar a consulta inicial com a leitura seguinte. O teste de permissões tenta ler uma chave fora do prefixo autorizado. Uma recusa é o resultado esperado.

### Teste de falha

Execute apenas nesta VM de teste. O comando abaixo para o principal com SHUTDOWN NOSAVE, espera a eleição e pede ao controlador que reinicie o processo antigo. A rotina verifica a escrita no novo principal e a leitura nas três instâncias.

```powershell
.\.venv\Scripts\python.exe -m alta_disponibilidade failover
```

Para desligar, execute o comando a seguir no segundo terminal e aguarde o primeiro encerrar.

```powershell
.\.venv\Scripts\python.exe -m infra.maquina --parar
```

## Arquitetura e restrições

- Redis nas portas 17379 a 17381 e Sentinel nas portas 27379 a 27381, com encaminhamento somente em 127.0.0.1.
- TLS mútuo, contas separadas e escopo de acesso da aplicação limitado a `loja:*`.
- AOF com sincronização a cada segundo e snapshots RDB. Limite de 64 MiB por instância e descarte de chaves por uso recente.
- Quórum de dois Sentinels. O cliente confere o principal indicado pela maioria.
- As instâncias da demonstração compartilham máquina, disco e autoridade certificadora. Este arranjo serve ao experimento local.

[QEMU](https://www.qemu.org/download/) · [Alpine Linux](https://alpinelinux.org/downloads/) · [Imagem oficial do Redis](https://hub.docker.com/_/redis)
